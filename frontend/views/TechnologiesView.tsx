import type { TechnologiesContent } from "@/models/contentTypes";
import { PageHeaderView } from "./components/PageHeaderView";

interface TechnologiesViewProps {
  readonly content: TechnologiesContent;
}

export function TechnologiesView({ content }: TechnologiesViewProps) {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-6 py-12 sm:py-16">
      <section className="md-card-elevated rounded-[28px] p-6 sm:p-10">
        <PageHeaderView header={content.header} />

        <div className="mt-8 flex flex-col gap-8">
          {content.categories.map((category, index) => {
            const headingId = `technology-category-${index}`;
            return (
              <section key={category.name} aria-labelledby={headingId}>
                <h2
                  id={headingId}
                  className="mb-3 text-xl font-semibold text-on-surface"
                >
                  {category.name}
                </h2>
                <ul className="grid gap-4 sm:grid-cols-2">
                  {category.items.map((technology) => (
                    <li
                      key={technology.name}
                      className="md-card flex flex-col rounded-2xl p-5 transition-transform duration-200 hover:-translate-y-0.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h3 className="text-base font-semibold text-on-surface">
                          {technology.name}
                        </h3>
                        <span className="rounded-full bg-primary-container px-3 py-1 text-xs font-medium text-on-primary-container">
                          {technology.role}
                        </span>
                      </div>
                      <p className="mt-2 text-sm leading-6 text-on-surface-variant">
                        {technology.description}
                      </p>
                    </li>
                  ))}
                </ul>
              </section>
            );
          })}
        </div>
      </section>
    </main>
  );
}
