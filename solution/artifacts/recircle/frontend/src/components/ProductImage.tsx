/* eslint-disable @next/next/no-img-element */
import { mediaUrl } from "@/lib/api";

export default function ProductImage({ src, alt, className = "" }: { src: string | null | undefined; alt: string; className?: string }) {
  if (!src) return <div className={`grid place-items-center rounded-[4px] border border-rule bg-mist text-[11px] text-secondary ${className}`}>No image</div>;
  return <img src={mediaUrl(src)} alt={alt} className={`rounded-[4px] border border-rule bg-white object-contain ${className}`} loading="lazy" />;
}
