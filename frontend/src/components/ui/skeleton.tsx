import type { CSSProperties } from "react";
import { cn } from "@/lib/utils";

/** Shimmering skeleton block for loading states. */
export function Skeleton({
  className,
  style,
}: {
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <div
      aria-hidden
      style={style}
      className={cn(
        "animate-shimmer rounded-md bg-neutral-800/60",
        className,
      )}
    />
  );
}

/** A stack of shimmer rows — used as list/table loading placeholders. */
export function SkeletonRows({ rows = 5, className }: { rows?: number; className?: string }) {
  return (
    <div className={cn("space-y-3 p-4", className)}>
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex items-center gap-4">
          <Skeleton className="h-4 w-20" />
          <Skeleton className="h-4 flex-1" style={{ animationDelay: `${i * 90}ms` } as CSSProperties} />
          <Skeleton className="h-4 w-16" />
          <Skeleton className="h-6 w-20 rounded-full" />
        </div>
      ))}
    </div>
  );
}
