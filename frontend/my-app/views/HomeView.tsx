import Image from "next/image";
import type { HomeContent } from "@/models/contentTypes";
import { ActionButtonView } from "./components/ActionButtonView";

interface HomeViewProps {
  readonly content: HomeContent;
}

export function HomeView({ content }: HomeViewProps) {
  const { hero, highlights } = content;

  return (
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-8 px-6 py-12 sm:py-16">
      <section className="md-card-elevated relative overflow-hidden rounded-[28px] p-8 sm:p-12">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <span className="inline-flex items-center gap-2 rounded-full bg-secondary-container px-3.5 py-1.5 text-xs font-semibold text-on-secondary-container">
            <span className="h-2 w-2 rounded-full bg-current" />
            {hero.badge}
          </span>
          <Image
            className="h-4 w-auto opacity-80 dark:invert"
            src="/next.svg"
            alt="Next.js logo"
            width={100}
            height={20}
            priority
          />
        </div>

        <h1 className="max-w-xl text-3xl font-semibold tracking-tight text-on-surface sm:text-4xl sm:leading-tight">
          {hero.titlePrefix}{" "}
          <span className="text-primary">{hero.titleAccent}</span>
        </h1>

        <p className="mt-4 max-w-2xl text-base leading-7 text-on-surface-variant sm:text-lg">
          {hero.descriptionLead}{" "}
          <code className="rounded-lg bg-surface-container-high px-2 py-0.5 font-mono text-[0.9em] text-on-surface">
            {hero.routeHint}
          </code>
          {hero.descriptionTail}
        </p>

        <div className="mt-8 flex flex-wrap items-center gap-3">
          {hero.actions.map((action) => (
            <ActionButtonView
              key={action.href}
              href={action.href}
              variant={action.variant}
              external={action.external}
            >
              {action.label}
              {!action.external && <span aria-hidden="true">→</span>}
            </ActionButtonView>
          ))}
        </div>
      </section>

      <section aria-label="Cechy motywu" className="grid gap-4 sm:grid-cols-3">
        {highlights.map((item) => (
          <article
            key={item.title}
            className="md-card flex flex-col gap-3 rounded-3xl p-6 transition-transform duration-200 hover:-translate-y-0.5"
          >
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-primary-container">
              <Image
                src={item.icon}
                alt={item.alt}
                width={20}
                height={20}
                className="h-5 w-5 dark:invert"
              />
            </div>
            <h2 className="text-base font-semibold text-on-surface">
              {item.title}
            </h2>
            <p className="text-sm leading-6 text-on-surface-variant">
              {item.description}
            </p>
          </article>
        ))}
      </section>
    </main>
  );
}
