import { Slot } from "@radix-ui/react-slot";
import { cva } from "class-variance-authority";
import { cn } from "../../lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-2xl border-[3px] border-ink font-black transition active:translate-x-[2px] active:translate-y-[2px] active:shadow-none disabled:pointer-events-none disabled:opacity-45",
  {
    variants: {
      variant: {
        default: "bg-tomato text-white shadow-stamp",
        banana: "bg-banana text-ink shadow-stamp",
        mint: "bg-mint text-ink shadow-stamp",
        outline: "bg-card text-ink shadow-stamp",
        ghost: "border-transparent bg-transparent shadow-none",
      },
      size: {
        default: "h-11 px-4 text-base",
        lg: "h-12 px-5 text-lg",
        sm: "h-9 px-3 text-sm",
        icon: "h-10 w-10",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

export function Button({ className, variant, size, asChild = false, type = "button", ...props }) {
  const Comp = asChild ? Slot : "button";
  return <Comp className={cn(buttonVariants({ variant, size }), className)} type={asChild ? undefined : type} {...props} />;
}

export { buttonVariants };
