import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

/** Assemble des classes Tailwind ; en cas de conflit, la dernière l'emporte (convention shadcn/ui). */
export function cn(...classes) {
  return twMerge(clsx(classes));
}
