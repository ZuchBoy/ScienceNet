import type { TechnologiesContent } from "@/models/contentTypes";
import { PageHeaderView } from "./components/PageHeaderView";

interface TechnologiesViewProps {
  readonly content: TechnologiesContent;
}

export function TechnologiesView({ content }: TechnologiesViewProps) {
  return (
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col justify-center px-6 py-12 sm:py-16">
      <section className="md-card-elevated rounded-[28px] p-8 sm:p-12">
        <PageHeaderView header={content.header} />

        <ul className="mt-8 grid gap-4">
          {content.frameworks.map((framework) => (
            <li
              key={framework.name}
              className="rounded-2xl border border-outline bg-surface-container-high p-6 transition-transform duration-200 hover:-translate-y-0.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-semibold text-on-surface">
                  {framework.name}
                </h2>
                <span className="rounded-full bg-primary-container px-3 py-1 text-xs font-medium text-on-primary-container">
                  {framework.badge}
                </span>
              </div>
              <p className="mt-2 text-sm leading-6 text-on-surface-variant">
                {framework.description}
              </p>
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
