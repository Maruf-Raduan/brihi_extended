import { Suspense } from "react";

import { LandDetail } from "@/components/land/land-detail";
import { Skeleton } from "@/components/ui/skeleton";

export default function LandPage() {
  // LandDetail reads the id and ?tab= on the client; Suspense lets the shell prerender.
  return (
    <Suspense fallback={<Skeleton className="h-64 w-full" />}>
      <LandDetail />
    </Suspense>
  );
}
