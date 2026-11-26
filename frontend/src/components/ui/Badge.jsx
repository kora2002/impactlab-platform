import { cn } from "../../lib/utils";

// Pastille façon shadcn/ui : la couleur accompagne toujours un libellé, jamais seule
const VARIANTES = {
  default: "bg-muted text-muted-foreground",
  primary: "bg-secondary text-secondary-foreground",
  success: "bg-success-soft text-success",
  warning: "bg-warning-soft text-warning",
  destructive: "bg-destructive-soft text-destructive",
};

export function Badge({ className, variant = "default", ...props }) {
  return (
    <span
      className={cn("inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-semibold", VARIANTES[variant], className)}
      {...props}
    />
  );
}
