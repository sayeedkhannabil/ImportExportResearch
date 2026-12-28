from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: UUID = Field(default_factory=uuid4)
    kind: Literal["Supplier", "Competitor", "Interview", "Freight"]
    observed: date
    party: str = Field(min_length=1, max_length=200)
    reference: str = Field(min_length=1, max_length=700)
    notes: str = Field(default="", max_length=4000)
    checked: bool = False
    amount: Decimal | None = Field(None, ge=0, max_digits=18, decimal_places=6)
    currency: str | None = Field(None, pattern="^[A-Z]{3}$")
    unit: str = Field("", max_length=100)
    quantity: int | None = Field(None, ge=1)
    moq: int | None = Field(None, ge=1)
    terms: str = Field("", max_length=200)
    expires: date | None = None
    origin: str = Field("", max_length=200)
    destination: str = Field("", max_length=200)
    mode: str = Field("", max_length=100)

    @model_validator(mode="after")
    def validate_observation(self):
        if self.observed > date.today() or (
            self.expires and self.expires < self.observed
        ):
            raise ValueError("Check observation and expiry dates")
        if self.kind == "Interview":
            if not self.notes or self.amount is not None:
                raise ValueError("Record interview findings separately from prices")
        elif (
            self.amount is None
            or not self.currency
            or not self.unit
            or not self.quantity
        ):
            raise ValueError("Price, currency, quantity and unit required")
        if self.kind == "Freight" and (
            not all(
                [self.origin, self.destination, self.mode, self.expires, self.terms]
            )
            or self.origin.casefold() == self.destination.casefold()
        ):
            raise ValueError(
                "Freight requires distinct endpoints, mode, charges included and expiry"
            )
        return self
