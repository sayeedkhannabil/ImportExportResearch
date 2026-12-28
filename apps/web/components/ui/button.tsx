import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import { twMerge } from 'tailwind-merge'
import { clsx } from 'clsx'
const variants = cva(
  'inline-flex items-center justify-center gap-2 rounded-lg font-medium disabled:opacity-50',
  {
    variants: { variant: { default: 'primary', outline: 'outlined', ghost: 'ghost' } },
    defaultVariants: { variant: 'outline' },
  },
)
export function Button({
  asChild,
  variant,
  className,
  ...props
}: React.ComponentProps<'button'> & VariantProps<typeof variants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot : 'button'
  return <Comp className={twMerge(clsx(variants({ variant }), className))} {...props} />
}
