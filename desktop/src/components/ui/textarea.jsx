import { cn } from "../../lib/utils";

export function Textarea({ className, ...props }) {
  return (
    <textarea
      className={cn(
        "flex min-h-[88px] w-full rounded-2xl border-[3px] border-ink bg-white px-4 py-3 text-base text-ink shadow-stamp outline-none placeholder:text-ink/40 focus:bg-banana/30",
        className,
      )}
      {...props}
    />
  );
}
