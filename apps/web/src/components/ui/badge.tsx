import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium tracking-wide transition-colors",
  {
    variants: {
      variant: {
        default: "border-transparent bg-primary text-primary-foreground",
        secondary: "border-border bg-secondary text-secondary-foreground",
        outline: "border-border text-foreground bg-transparent",
        demo: "border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300 font-mono uppercase text-[10px]",
        critical: "border-red-500/30 bg-red-500/10 text-red-700 dark:text-red-300",
        high: "border-orange-500/30 bg-orange-500/10 text-orange-800 dark:text-orange-300",
        moderate: "border-amber-500/30 bg-amber-500/10 text-amber-800 dark:text-amber-300",
        positive: "border-emerald-600/30 bg-emerald-600/10 text-emerald-800 dark:text-emerald-300",
        muted: "border-border bg-muted text-muted-foreground",
      },
    },
    defaultVariants: {
      variant: "secondary",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
