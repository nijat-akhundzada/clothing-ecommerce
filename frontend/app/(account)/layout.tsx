import type { ReactNode } from "react";

import { RequireAuth } from "@/lib/auth";

export default function AccountLayout({ children }: { children: ReactNode }) {
  return <div className="shell page-content"><RequireAuth>{children}</RequireAuth></div>;
}
