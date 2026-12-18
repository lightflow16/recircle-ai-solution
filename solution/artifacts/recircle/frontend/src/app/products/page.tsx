import { Suspense } from "react";
import ProductsView from "./ProductsView";

export default function Page() {
  return (
    <Suspense fallback={<div className="h-48 bg-black" />}>
      <ProductsView />
    </Suspense>
  );
}
