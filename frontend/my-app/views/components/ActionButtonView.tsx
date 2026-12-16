import Link from "next/link";
import type { ReactNode } from "react";
import type { ActionVariant } from "@/models/contentTypes";

interface ActionButtonViewProps {
  readonly href: string;
  readonly variant: ActionVariant;
  readonly external?: boolean;
  readonly children: ReactNode;
}

const VARIANT_CLASSES: Record<ActionVariant, string> = {
  primary:
    "bg-primary px-6 text-on-primary shadow-sm hover:brightness-110 active:scale-[0.99]",
  tonal:
    "bg-primary-container px-5 text-on-primary-container hover:brightness-95",
  outlined:
    "border border-outline-strong px-5 text-on-surface hover:bg-surface-container-high",
};

const BASE_BUTTON_CLASSES =
  "inline-flex h-11 items-center justify-center gap-2 rounded-full text-sm font-medium transition-all";

export function ActionButtonView({
  href,
  variant,
  external = false,
  children,
}: ActionButtonViewProps) {
  const className = `${BASE_BUTTON_CLASSES} ${VARIANT_CLASSES[variant]}`;

  if (external) {
    return (
      <a
        className={className}
        href={href}
        target="_blank"
        rel="noopener noreferrer"
      >
        {children}
      </a>
    );
  }

  return (
    <Link className={className} href={href}>
      {children}
    </Link>
  );
}
