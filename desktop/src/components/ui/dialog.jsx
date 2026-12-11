import * as Dialog from "@radix-ui/react-dialog";
import { cn } from "../../lib/utils";

export const DialogRoot = Dialog.Root;

export function DialogContent({ title, children, className }) {
  return (
    <Dialog.Portal>
      <Dialog.Overlay className="fixed inset-0 z-50 bg-ink/45" />
      <Dialog.Content
        className={cn(
          "fixed left-1/2 top-1/2 z-50 w-[min(92vw,520px)] -translate-x-1/2 -translate-y-1/2 rounded-[28px] border-[3px] border-ink bg-card p-5 shadow-stampLg",
          className,
        )}
      >
        <div className="mb-3 flex items-start justify-between gap-3">
          <Dialog.Title className="font-display text-3xl leading-none">{title}</Dialog.Title>
          <Dialog.Close className="rounded-full border-[3px] border-ink bg-banana px-3 py-1 text-sm font-black">关</Dialog.Close>
        </div>
        {children}
      </Dialog.Content>
    </Dialog.Portal>
  );
}
