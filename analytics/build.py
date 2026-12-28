from pipelines.refresh import DATA, REGIONS


def build(db, tables, out):
    for name, item in tables.items():
        db.read_parquet(str(DATA / item["file"])).create_view(name)
    db.execute("create temp table regions as select unnest(?) as region", [REGIONS])
    db.execute(r"""
 create temp table flows as select year,GEO as region,Product as product,"Trade flow detail" as flow,amount,VECTOR as vector,STATUS as flag,
 case when year>=2022 then 2022 when year>=2014 then 2014 when year=2013 then 2013 else 2010 end as vintage
 from trade where GEO in (select region from regions) and (Product='Total goods' or regexp_matches(Product,'\[(MPG|ENE|IMG)'));
 create temp table routes as select year,region as origin,substr(flow,4) as destination,product,amount,vector,flag,vintage from flows where flow like 'To %' and region!='Canada' and region!=substr(flow,4) and substr(flow,4) in (select region from regions);
 create temp table mix as select year,destination as region,product,sum(amount) as observed,count(amount) as suppliers,
 case when sum(amount)>0 and min(amount)>=0 then sum(amount::double^2)/(sum(amount)::double^2) end as hhi
 from routes group by all;
 create temp table output_data as select year,GEO as region,Product as product,
 max(amount) filter("Supply and use"='Supply' and Industry='Total industries') as production,
 max(amount) filter("Supply and use"='Use' and Industry='Total industries') as industrial_use,
 case when count(*) filter("Supply and use"='Use' and Industry like 'Household final consumption expenditure%' and amount is null)=0
 then sum(amount) filter("Supply and use"='Use' and Industry like 'Household final consumption expenditure%') end as household_use
 from supply where Industry='Total industries' or Industry like 'Household final consumption expenditure%' group by all;
 create temp table wide as
 with w as (select year,region,product,vintage,
 max(amount) filter(flow='International imports') as international_imports,
 max(amount) filter(flow='International exports') as international_exports,
 max(amount) filter(flow='Interprovincial imports' and region!='Canada') as domestic_imports,
 max(amount) filter(flow='Interprovincial exports' and region!='Canada') as domestic_exports,
 max(amount) filter(flow='Total supply') as supply_available,
 string_agg(flow||'='||coalesce(nullif(flag,''),'missing'),'; ' order by flow) filter(amount is null) as missing_flows,
 string_agg(vector,',' order by flow) as vectors
 from flows where flow not like 'To %' group by all)
 select w.*,international_imports+if(region='Canada',0,domestic_imports) as imports,
 international_exports+if(region='Canada',0,domestic_exports) as exports,
 international_exports-international_imports as international_balance,
 domestic_exports-domestic_imports as domestic_balance,
 exports-imports as balance,
 if(region!='Canada' and supply_available>0,100*imports::double/supply_available,NULL) as dependency,
 production,industrial_use,household_use,observed,suppliers,hhi,
 if(domestic_imports>0,100*observed::double/domestic_imports,NULL) as coverage,
 production+imports-exports as availability
 from w left join output_data using(year,region,product) left join mix using(year,region,product);
 -- Canadian domestic use can be derived only from complete regional coverage.
 update wide set supply_available=totals.national_demand from
 (select year,product,sum(supply_available) as national_demand from wide where region!='Canada'
 group by year,product having count(supply_available)=13) totals
 where wide.region='Canada' and wide.year=totals.year and wide.product=totals.product;
 create temp table annual as select a.*,
 if(b.imports>0,100*(a.imports/b.imports-1),NULL) as import_growth,
 if(b.exports>0,100*(a.exports/b.exports-1),NULL) as export_growth,
 if(b.production>0,100*(a.production/b.production-1),NULL) as production_growth,
 if(b.supply_available>0,100*(a.supply_available/b.supply_available-1),NULL) as demand_growth,
 if(b.international_imports>0,100*(a.international_imports/b.international_imports-1),NULL) as foreign_growth,
 if(b.domestic_imports>0,100*(a.domestic_imports/b.domestic_imports-1),NULL) as domestic_growth,
 b.balance as prior_balance
 from wide a left join wide b on b.year=a.year-1 and a.region=b.region and a.product=b.product and (a.vintage=b.vintage or a.product='Total goods');
 create temp table gaps as
 select year,region,flow,max(amount) filter(product='Total goods') as published,sum(amount) filter(product!='Total goods') as selected,
 published-selected as residual,if(published>0,100*residual/published,null) as gap_pct
 from flows where flow in ('International imports','International exports','Interprovincial imports','Interprovincial exports') and (region!='Canada' or flow not like 'Interprovincial%') group by all;
 create temp table spending as
 with h as (
 select year,GEO as region,Estimates as category,Prices as basis,amount,VECTOR as vector,STATUS as flag from households where Prices in ('Current prices','2017 constant prices')
 union all select year,GEO,Estimates,Prices,amount,VECTOR,STATUS from goods),
 amounts as (select h.*,p.amount as population,if(p.amount>0,h.amount/p.amount,NULL) as per_capita,
 if(t.amount>0 and h.basis='Current prices',100*h.amount/t.amount,NULL) as share
 from h left join population p on p.year=h.year and p.GEO=h.region
 left join h t on t.year=h.year and t.region=h.region and t.basis=h.basis and t.category='Household final consumption expenditure')
 select a.*,if(b.amount>0,100*(a.amount/b.amount-1),null) as growth,
 if(b.per_capita>0,100*(a.per_capita/b.per_capita-1),null) as capita_growth
 from amounts a left join amounts b on a.year=b.year+1 and a.region=b.region and a.category=b.category and a.basis=b.basis;
 """)
    # Require headline coverage at the common release, not just a valid schema.
    latest = int(tables["trade"]["latest"])
    count = db.execute(
        """select count(*) from annual where year=? and product='Total goods'
        and imports is not null and exports is not null and balance is not null""",
        [latest],
    ).fetchone()[0]
    if count != len(REGIONS):
        raise ValueError("Incomplete external trade totals")
    if db.execute(
        """select count(*) from spending where year=? and basis='Current prices'
       and category='Household final consumption expenditure' and region in (select region from regions)
       and amount is not null and population>0""",
        [latest],
    ).fetchone()[0] != len(REGIONS):
        raise ValueError("Spending or population coverage failed for common trade year")
    if db.execute(
        """select count(*) from output_data where year=? and product='Total products'
       and region in (select region from regions) and production is not null""",
        [int(tables["supply"]["latest"])],
    ).fetchone()[0] != len(REGIONS):
        raise ValueError("Missing all-industry production")
    for name, keys in {
        "annual": "year,region,product",
        "gaps": "year,region,flow",
        "routes": "year,origin,destination,product",
        "spending": "year,region,category,basis",
        "output_data": "year,region,product",
    }.items():
        if db.execute(
            f"select 1 from {name} group by {keys} having count(*)>1 limit 1"
        ).fetchone():
            raise ValueError("Ambiguous grain " + name)
        db.table(name).to_parquet(str(out / (name + ".parquet")), compression="zstd")
