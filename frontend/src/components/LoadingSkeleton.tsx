interface TableSkeletonProps {
  rows?: number;
  cols?: number;
}

export const TableSkeleton = ({ rows = 5, cols = 6 }: TableSkeletonProps) => (
  <div className="space-y-3 p-4">
    {/* Header skeleton */}
    <div className="flex gap-4">
      {Array.from({ length: cols }).map((_, j) => (
        <div key={`head-${j}`} className="skeleton h-4 flex-1" />
      ))}
    </div>
    {/* Row skeletons */}
    {Array.from({ length: rows }).map((_, i) => (
      <div key={`row-${i}`} className="flex gap-4">
        {Array.from({ length: cols }).map((_, j) => (
          <div key={`cell-${i}-${j}`} className="skeleton h-5 flex-1" />
        ))}
      </div>
    ))}
  </div>
);

export const CardSkeleton = () => (
  <div className="border border-border p-6 space-y-4">
    <div className="skeleton h-5 w-1/3" />
    <div className="skeleton h-4 w-2/3" />
    <div className="skeleton h-10 w-full" />
  </div>
);
