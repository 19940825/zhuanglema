import { cn } from "../../lib/utils";

export function Input({ className, ...props }) {
  return (
    <input
      className={cn(
        "flex h-12 w-full rounded-2xl border-[3px] border-ink bg-white px-4 text-base text-ink shadow-stamp outline-none placeholder:text-ink/40 focus:bg-banana/30",
        className,
      )}
      {...props}
    />
  );
}
