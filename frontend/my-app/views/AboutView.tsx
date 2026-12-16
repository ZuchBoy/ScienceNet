import type { AboutContent } from "@/models/contentTypes";
import { PageHeaderView } from "./components/PageHeaderView";

interface AboutViewProps {
  readonly content: AboutContent;
}

export function AboutView({ content }: AboutViewProps) {
  return (
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col justify-center px-6 py-12 sm:py-16">
      <section className="md-card-elevated rounded-[28px] p-8 sm:p-12">
        <PageHeaderView
          header={content.header}
          leadingSlot={
            <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-primary text-xl font-bold text-on-primary shadow-sm">
              {content.monogram}
            </div>
          }
        />

        <div className="mt-8 grid gap-4 sm:grid-cols-2">
          <div className="rounded-2xl bg-surface-container-high p-5">
            <h2 className="text-sm font-semibold text-on-surface">
              {content.aboutCardTitle}
            </h2>
            <p className="mt-2 text-sm leading-6 text-on-surface-variant">
              {content.aboutDescriptionLead}{" "}
              <code className="rounded bg-surface-container px-1.5 py-0.5 font-mono text-xs text-on-surface">
                {content.aboutRouteCode}
              </code>{" "}
              {content.aboutDescriptionTail}
            </p>
          </div>

          <div className="rounded-2xl bg-surface-container-high p-5">
            <h2 className="text-sm font-semibold text-on-surface">
              {content.stackCardTitle}
            </h2>
            <div className="mt-3 flex flex-wrap gap-2">
              {content.stackChips.map((chip) => (
                <span
                  key={chip}
                  className="rounded-full border border-outline bg-surface-container px-3 py-1 text-xs font-medium text-on-surface-variant"
                >
                  {chip}
                </span>
              ))}
            </div>
          </div>
        </div>
      </section>
    </main>
  );
}
