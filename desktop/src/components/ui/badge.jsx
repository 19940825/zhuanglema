import { cva } from "class-variance-authority";
import { cn } from "../../lib/utils";

const badgeVariants = cva(
  "inline-flex items-center rounded-full border-2 border-ink px-2.5 py-0.5 text-xs font-black",
  {
    variants: {
      variant: {
        default: "bg-banana text-ink",
        tomato: "bg-tomato text-white",
        mint: "bg-mint text-ink",
        outline: "bg-card text-ink",
      },
    },
    defaultVariants: { variant: "default" },
  },
);

export function Badge({ className, variant, ...props }) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
