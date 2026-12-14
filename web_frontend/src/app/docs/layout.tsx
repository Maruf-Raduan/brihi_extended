import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Docs",
  description: "Live documentation of brihi: how the advice works, the REST API read from the running server, and the MCP server.",
};

export default function DocsLayout({ children }: { children: ReactNode }) {
  return children;
}
