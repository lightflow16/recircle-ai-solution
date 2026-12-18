import { Suspense } from "react";
import CaseWorkspace from "./CaseWorkspace";

export default function Page() {
  return (
    <Suspense fallback={<div className="h-64 bg-black" />}>
      <CaseWorkspace />
    </Suspense>
  );
}
