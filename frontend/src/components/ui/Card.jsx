import { cn } from "../../lib/utils";

// Carte façon shadcn/ui
export function Card({ className, ...props }) {
  return <div className={cn("rounded-xl border border-border bg-card text-card-foreground shadow-[0_1px_2px_rgba(0,0,0,0.05)]", className)} {...props} />;
}

export function CardHeader({ className, ...props }) {
  return <div className={cn("flex flex-col gap-1 p-5", className)} {...props} />;
}

export function CardTitle({ className, ...props }) {
  return <h2 className={cn("text-[15px] font-semibold leading-snug", className)} {...props} />;
}

export function CardDescription({ className, ...props }) {
  return <p className={cn("text-[13.5px] text-muted-foreground", className)} {...props} />;
}

export function CardContent({ className, ...props }) {
  return <div className={cn("p-5 pt-4", className)} {...props} />;
}

export function CardFooter({ className, ...props }) {
  return <div className={cn("flex flex-wrap items-center gap-2 p-5 pt-0", className)} {...props} />;
}
