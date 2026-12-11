import * as Dialog from "@radix-ui/react-dialog";
import { Slot } from "@radix-ui/react-slot";
import { cva } from "class-variance-authority";
import { cn } from "../lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 rounded-2xl border-[3px] border-ink font-black disabled:opacity-45",
  {
    variants: {
      variant: {
        default: "bg-tomato text-white shadow-stamp",
        banana: "bg-banana text-ink shadow-stamp",
        mint: "bg-mint text-ink shadow-stamp",
        outline: "bg-card text-ink shadow-stamp",
      },
      size: {
        default: "h-11 px-4",
        sm: "h-9 px-3 text-sm",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

export function Button({ className, variant, size, asChild = false, type = "button", ...props }) {
  const Comp = asChild ? Slot : "button";
  return <Comp className={cn(buttonVariants({ variant, size }), className)} type={asChild ? undefined : type} {...props} />;
}

export function Input({ className, ...props }) {
  return <input className={cn("h-11 w-full rounded-2xl border-[3px] border-ink bg-white px-3 shadow-stamp outline-none", className)} {...props} />;
}

export function Textarea({ className, ...props }) {
  return <textarea className={cn("min-h-[220px] w-full rounded-2xl border-[3px] border-ink bg-white p-3 font-mono text-sm shadow-stamp outline-none", className)} {...props} />;
}

export function Badge({ children, tone = "banana" }) {
  const toneClass = tone === "tomato" ? "bg-tomato text-white" : tone === "mint" ? "bg-mint" : "bg-banana";
  return <span className={`inline-flex rounded-full border-2 border-ink px-2 py-0.5 text-xs font-black ${toneClass}`}>{children}</span>;
}

export function DialogRoot(props) {
  return <Dialog.Root {...props} />;
}

export function DialogContent({ title, children, className }) {
  return (
    <Dialog.Portal>
      <Dialog.Overlay className="fixed inset-0 z-50 bg-ink/45" />
      <Dialog.Content className={cn("fixed left-1/2 top-[6vh] z-50 max-h-[88vh] w-[min(96vw,920px)] -translate-x-1/2 overflow-auto rounded-[28px] border-[3px] border-ink bg-card p-5 shadow-stampLg", className)}>
        <div className="mb-3 flex items-start justify-between gap-3">
          <Dialog.Title className="font-display text-3xl">{title}</Dialog.Title>
          <Dialog.Close className="rounded-full border-[3px] border-ink bg-banana px-3 py-1 text-sm font-black">关</Dialog.Close>
        </div>
        {children}
      </Dialog.Content>
    </Dialog.Portal>
  );
}
