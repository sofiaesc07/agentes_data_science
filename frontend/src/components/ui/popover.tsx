import * as React from "react";
import * as P from "@radix-ui/react-popover";
import { cn } from "@/lib/utils";

export const Popover = P.Root;
export const PopoverTrigger = P.Trigger;
export const PopoverAnchor = P.Anchor;
export function PopoverContent({ className, align = "end", sideOffset = 6, ...p }: React.ComponentProps<typeof P.Content>) {
  return (
    <P.Portal>
      <P.Content align={align} sideOffset={sideOffset} onOpenAutoFocus={(e) => e.preventDefault()} className={cn("z-50 w-80 rounded-lg border bg-popover p-3 text-popover-foreground shadow-lg outline-none", className)} {...p} />
    </P.Portal>
  );
}
