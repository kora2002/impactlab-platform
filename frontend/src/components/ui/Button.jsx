import { cva } from "class-variance-authority";
import { cn } from "../../lib/utils";

// Bouton façon shadcn/ui, aux couleurs de la charte (jetons dans styles/global.css)
const variantes = cva(
  "inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-md py-0 text-[13.5px] font-medium transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-ring/40 disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground shadow-[0_1px_2px_rgba(0,0,0,0.05)] hover:bg-primary/90",
        outline: "border border-input bg-card text-foreground shadow-[0_1px_2px_rgba(0,0,0,0.05)] hover:bg-accent hover:text-accent-foreground",
        secondary: "bg-secondary text-secondary-foreground hover:bg-secondary/80",
        ghost: "bg-transparent text-foreground hover:bg-accent hover:text-accent-foreground",
        success: "bg-success text-white shadow-sm hover:bg-success/90",
        destructive: "bg-destructive text-white shadow-sm hover:bg-destructive/90",
        "destructive-outline": "border border-destructive/30 bg-card text-destructive hover:bg-destructive-soft",
      },
      size: {
        default: "h-9 px-4",
        sm: "h-8 px-3 text-[12.5px]",
        lg: "h-10 px-5 text-[14.5px]",
        icon: "size-9 px-0",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

export function Button({ className, variant, size, type = "button", ...props }) {
  return <button type={type} className={cn(variantes({ variant, size }), className)} {...props} />;
}
