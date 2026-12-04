import Image from "next/image";
import Link from "next/link";

import { cn } from "@/lib/utils";

export function Logo({ size = 40, className }: { size?: number; className?: string }) {
  return <Image src="/logo.png" alt="" width={size} height={size} priority className={cn("rounded-[22%]", className)} />;
}

/** Logo + the "ব্রীহি brihi" wordmark. */
export function Brand({ href = "/", light = false, className }: { href?: string; light?: boolean; className?: string }) {
  return (
    <Link href={href} className={cn("inline-flex items-center gap-2.5", className)} aria-label="brihi">
      <Logo size={36} />
      <span className="flex items-baseline gap-1.5 leading-none">
        <span className={cn("font-bn text-xl font-extrabold", light ? "text-[#f3e7b8]" : "text-primary")}>ব্রীহি</span>
        <span className={cn("text-sm font-semibold tracking-tight", light ? "text-[#d9e6a8]" : "text-muted-foreground")}>brihi</span>
      </span>
    </Link>
  );
}
