import type { ReactNode } from "react";
import type { PageHeaderContent } from "@/models/contentTypes";
import { ActionButtonView } from "./ActionButtonView";

interface PageHeaderViewProps {
  readonly header: PageHeaderContent;
  readonly leadingSlot?: ReactNode;
}

export function PageHeaderView({ header, leadingSlot }: PageHeaderViewProps) {
  return (
    <div className="flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-center gap-4">
        {leadingSlot}
        <div>
          <span className="inline-block rounded-full bg-secondary-container px-3 py-1 text-xs font-semibold text-on-secondary-container">
            {header.badge}
          </span>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-on-surface sm:text-4xl">
            {header.title}
          </h1>
        </div>
      </div>

      <div className="self-start sm:self-center">
        <ActionButtonView href={header.backHref} variant="tonal">
          <span aria-hidden="true">←</span>
          {header.backLabel}
        </ActionButtonView>
      </div>
    </div>
  );
}
