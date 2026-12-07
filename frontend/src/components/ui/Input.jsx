import { cn } from "../../lib/utils";

// Champs de formulaire façon shadcn/ui ; le focus visible vient des règles de base (styles/global.css)
const champ = "w-full rounded-md border border-input bg-card px-3 text-[13.5px] shadow-[0_1px_2px_rgba(0,0,0,0.05)] text-foreground placeholder:text-muted-foreground disabled:cursor-not-allowed disabled:opacity-50";

export function Input({ className, ...props }) {
  return <input className={cn(champ, "h-9", className)} {...props} />;
}

export function Textarea({ className, ...props }) {
  return <textarea className={cn(champ, "min-h-20 py-2", className)} {...props} />;
}

export function Select({ className, ...props }) {
  return <select className={cn(champ, "h-9 pr-8", className)} {...props} />;
}

export function Label({ className, ...props }) {
  return <label className={cn("mb-1.5 block text-[13.5px] font-semibold text-foreground", className)} {...props} />;
}
