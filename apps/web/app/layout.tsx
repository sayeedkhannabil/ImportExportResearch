import './style.css'
export const metadata = {
  title: 'Northline · Canadian economic intelligence',
  description: 'Explore Canadian trade, production and household expenditure.',
}
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-CA">
      <body>{children}</body>
    </html>
  )
}
