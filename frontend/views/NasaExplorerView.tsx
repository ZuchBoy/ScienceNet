"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { NasaExplorerController } from "@/controllers/NasaExplorerController";
import { NASA_RESULTS_PER_PAGE } from "@/models/NasaApiClient";
import type {
  MediaFilter,
  MediaModalPayload,
  NasaMediaEntry,
} from "@/models/NasaMediaEntry";

interface NasaExplorerViewProps {
  readonly controller?: NasaExplorerController;
}

interface MediaEntryGroup {
  readonly nasaId: string;
  articleEntry?: NasaMediaEntry;
  pictureEntry?: NasaMediaEntry;
}

const FILTER_OPTIONS: readonly { readonly value: MediaFilter; readonly label: string }[] = [
  { value: "all", label: "Wszystkie" },
  { value: "article", label: "Artykuły" },
  { value: "picture", label: "Zdjęcia" },
];

function groupEntries(entries: readonly NasaMediaEntry[]): MediaEntryGroup[] {
  const groups = new Map<string, MediaEntryGroup>();
  for (const entry of entries) {
    let group = groups.get(entry.nasaId);
    if (!group) {
      group = { nasaId: entry.nasaId };
      groups.set(entry.nasaId, group);
    }

    if (entry.getKind() === "article") {
      group.articleEntry ??= entry;
    } else {
      group.pictureEntry ??= entry;
    }
  }
  return Array.from(groups.values());
}

export function NasaExplorerView({
  controller = NasaExplorerController.getInstance(),
}: NasaExplorerViewProps) {
  const [backendStatus, setBackendStatus] = useState<string>("Łączenie z API...");
  const [query, setQuery] = useState<string>("");
  const [activeQuery, setActiveQuery] = useState<string>("");
  const [entries, setEntries] = useState<readonly NasaMediaEntry[]>([]);
  const [filter, setFilter] = useState<MediaFilter>("all");
  const [loadingAction, setLoadingAction] = useState<"search" | "page" | null>(
    null
  );
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [totalHits, setTotalHits] = useState<number | null>(null);
  const [hasNextPage, setHasNextPage] = useState<boolean>(false);
  const [hasSearched, setHasSearched] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedModal, setSelectedModal] = useState<MediaModalPayload | null>(
    null
  );
  const requestInProgress = useRef<boolean>(false);
  const loading = loadingAction !== null;

  useEffect(() => {
    let active = true;

    async function loadBackendStatus() {
      try {
        const message = await controller.getBackendStatus();
        if (active) {
          setBackendStatus(message);
        }
      } catch (err) {
        if (active) {
          setBackendStatus(
            err instanceof Error ? err.message : "Brak połączenia z backendem"
          );
        }
      }
    }

    void loadBackendStatus();
    return () => {
      active = false;
    };
  }, [controller]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (requestInProgress.current) {
      return;
    }

    const normalizedQuery = query.trim();
    if (!normalizedQuery) {
      setError("Wpisz frazę wyszukiwania.");
      return;
    }

    requestInProgress.current = true;
    setLoadingAction("search");
    setError(null);
    setEntries([]);
    setQuery(normalizedQuery);
    setActiveQuery(normalizedQuery);
    setCurrentPage(1);
    setTotalHits(null);
    setHasNextPage(false);
    setHasSearched(true);

    try {
      const result = await controller.searchMedia(normalizedQuery, 1);
      setEntries(result.entries);
      setTotalHits(result.totalHits);
      setHasNextPage(result.hasNextPage);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Wystąpił błąd wyszukiwania."
      );
    } finally {
      requestInProgress.current = false;
      setLoadingAction(null);
    }
  }

  async function loadPage(page: number) {
    const totalPages =
      totalHits === null ? null : Math.ceil(totalHits / NASA_RESULTS_PER_PAGE);
    if (
      requestInProgress.current ||
      !activeQuery ||
      page < 1 ||
      page === currentPage ||
      (totalPages !== null && page > totalPages) ||
      (totalPages === null && page > currentPage && !hasNextPage)
    ) {
      return;
    }

    requestInProgress.current = true;
    setLoadingAction("page");
    setError(null);
    try {
      const result = await controller.searchMedia(activeQuery, page);
      setEntries(result.entries);
      setCurrentPage(page);
      setTotalHits((current) => result.totalHits ?? current);
      setHasNextPage(result.hasNextPage);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Nie udało się pobrać tej strony."
      );
    } finally {
      requestInProgress.current = false;
      setLoadingAction(null);
    }
  }

  const visibleEntries = controller.filterEntries(entries, filter);
  const groupedEntries = groupEntries(visibleEntries);
  const totalPages =
    totalHits === null ? null : Math.ceil(totalHits / NASA_RESULTS_PER_PAGE);
  const canGoNext =
    totalPages === null ? hasNextPage : currentPage < totalPages;

  return (
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-8 px-6 py-12 sm:py-16">
      <section className="md-card-elevated rounded-[28px] p-8 sm:p-10">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <span className="inline-flex items-center gap-2 rounded-full bg-secondary-container px-3.5 py-1.5 text-xs font-semibold text-on-secondary-container">
            <span className="h-2 w-2 rounded-full bg-current" />
            Przeglądarka artykułów i zdjęć NASA
          </span>
          <span className="rounded-full bg-surface-container-high px-3.5 py-1 text-xs font-medium text-on-surface-variant">
            {backendStatus}
          </span>
        </div>

        <h1 className="text-3xl font-semibold tracking-tight text-on-surface sm:text-4xl">
          Przeglądarka artykułów i zdjęć{" "}
          <span className="text-primary">NASA</span>
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-6 text-on-surface-variant sm:text-base">
          Przeglądaj artykuły naukowe oraz zdjęcia z biblioteki NASA w jednym
          wspólnym szablonie opartym na polimorfizmie.
        </p>

        <form
          onSubmit={handleSubmit}
          className="mt-6 flex flex-col gap-3 sm:flex-row"
        >
          <input
            type="search"
            aria-label="Szukaj w NASA"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Wpisz temat wyszukiwania..."
            disabled={loading}
            className="flex-1 rounded-full border border-outline-strong bg-surface-container-low px-5 py-3 text-sm text-on-surface outline-none transition focus:border-primary disabled:opacity-70"
          />
          <button
            type="submit"
            disabled={loading}
            aria-busy={loadingAction === "search"}
            className="inline-flex items-center justify-center gap-2 rounded-full bg-primary px-6 py-3 text-sm font-semibold text-on-primary transition hover:opacity-90 disabled:opacity-50"
          >
            {loadingAction === "search" && (
              <span
                aria-hidden="true"
                className="h-4 w-4 animate-spin rounded-full border-2 border-current border-r-transparent"
              />
            )}
            {loadingAction === "search" ? "Wyszukiwanie..." : "Szukaj"}
          </button>
          {loadingAction === "search" && (
            <span role="status" className="sr-only">
              Wyszukiwanie trwa
            </span>
          )}
        </form>

        <div
          className="mt-5 flex flex-wrap gap-2"
          role="group"
          aria-label="Filtr typu"
        >
          {FILTER_OPTIONS.map((option) => {
            const active = filter === option.value;
            return (
              <button
                key={option.value}
                type="button"
                onClick={() => setFilter(option.value)}
                className={`rounded-full px-4 py-1.5 text-xs font-semibold transition ${
                  active
                    ? "bg-primary-container text-on-primary-container"
                    : "bg-surface-container-high text-on-surface-variant hover:text-on-surface"
                }`}
              >
                {option.label}
              </button>
            );
          })}
        </div>

        {error && (
          <p
            role="alert"
            className="mt-4 rounded-2xl bg-primary-container px-4 py-3 text-sm font-medium text-on-primary-container"
          >
            {error}
          </p>
        )}
      </section>

      <section
        aria-label="Wyniki wyszukiwania NASA"
        className="grid gap-4 sm:grid-cols-2"
      >
        {groupedEntries.map((group) => {
          const articleEntry = group.articleEntry;
          const pictureEntry = group.pictureEntry;
          const primaryEntry = articleEntry ?? pictureEntry;
          if (!primaryEntry) {
            return null;
          }

          const thumbnailUrl = pictureEntry?.getThumbnailUrl();
          const previewEntry = articleEntry ?? pictureEntry ?? primaryEntry;
          const badgeLabel =
            filter === "all" && articleEntry && pictureEntry
              ? "Artykuł i zdjęcie"
              : primaryEntry.getBadgeLabel();

          return (
            <article
              key={group.nasaId}
              className="md-card flex flex-col justify-between gap-4 rounded-3xl p-6"
            >
              <div className="flex flex-col gap-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded-full bg-secondary-container px-3 py-1 text-xs font-semibold text-on-secondary-container">
                    {badgeLabel}
                  </span>
                  <span className="font-mono text-xs text-on-surface-variant">
                    {group.nasaId}
                  </span>
                </div>

                {thumbnailUrl && (
                  <div className="overflow-hidden rounded-2xl bg-surface-container-high">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={thumbnailUrl}
                      alt={primaryEntry.title}
                      loading="lazy"
                      className="h-44 w-full object-cover"
                    />
                  </div>
                )}

                <h2 className="text-lg font-semibold text-on-surface">
                  {primaryEntry.title}
                </h2>
                <p className="text-sm leading-6 text-on-surface-variant">
                  {previewEntry.getPreviewText()}
                </p>
              </div>

              <div className="flex flex-wrap gap-2">
                {articleEntry && (
                  <button
                    type="button"
                    onClick={() =>
                      setSelectedModal(articleEntry.getModalPayload())
                    }
                    className="rounded-full bg-primary-container px-4 py-2 text-xs font-semibold text-on-primary-container transition hover:opacity-90"
                  >
                    {articleEntry.getActionLabel()}
                  </button>
                )}
                {pictureEntry && (
                  <button
                    type="button"
                    onClick={() =>
                      setSelectedModal(pictureEntry.getModalPayload())
                    }
                    className="rounded-full bg-primary-container px-4 py-2 text-xs font-semibold text-on-primary-container transition hover:opacity-90"
                  >
                    {pictureEntry.getActionLabel()}
                  </button>
                )}
              </div>
            </article>
          );
        })}
        {hasSearched && !loading && entries.length === 0 && !error && (
          <p className="rounded-3xl bg-surface-container px-6 py-5 text-sm text-on-surface-variant sm:col-span-2">
            Nie znaleziono wyników dla tego zapytania.
          </p>
        )}
        {hasSearched &&
          !loading &&
          entries.length > 0 &&
          groupedEntries.length === 0 && (
            <p className="rounded-3xl bg-surface-container px-6 py-5 text-sm text-on-surface-variant sm:col-span-2">
              Brak wyników dla wybranego filtra.
            </p>
          )}
      </section>

      {hasSearched && totalPages !== 0 && (
        <nav
          aria-label="Paginacja wyników NASA"
          className="flex flex-wrap items-center justify-center gap-4"
        >
          <button
            type="button"
            aria-label="Poprzednia strona"
            onClick={() => void loadPage(currentPage - 1)}
            disabled={loading || currentPage <= 1}
            className="rounded-full bg-surface-container-high px-5 py-2.5 text-sm font-semibold text-on-surface transition hover:opacity-80 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Poprzednia
          </button>
          <span aria-live="polite" className="text-sm font-medium text-on-surface">
            {totalPages === null
              ? `Strona ${currentPage}`
              : `Strona ${currentPage} z ${totalPages}`}
          </span>
          <button
            type="button"
            aria-label="Następna strona"
            onClick={() => void loadPage(currentPage + 1)}
            disabled={loading || !canGoNext}
            className="rounded-full bg-surface-container-high px-5 py-2.5 text-sm font-semibold text-on-surface transition hover:opacity-80 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Następna
          </button>
          {loadingAction === "page" && (
            <span role="status" className="text-sm text-on-surface-variant">
              Wczytywanie strony...
            </span>
          )}
        </nav>
      )}

      {selectedModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={selectedModal.title}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs"
        >
          <div className="md-card-elevated max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-[28px] p-6 sm:p-8">
            <div className="mb-4 flex items-start justify-between gap-4">
              <div>
                <span className="inline-block rounded-full bg-secondary-container px-3 py-1 text-xs font-semibold text-on-secondary-container">
                  {selectedModal.kind === "article" ? "Artykuł" : "Zdjęcie"}
                </span>
                <h2 className="mt-2 text-xl font-semibold text-on-surface sm:text-2xl">
                  {selectedModal.title}
                </h2>
                <p className="mt-1 text-xs text-on-surface-variant">
                  {selectedModal.center} • {selectedModal.dateCreated} •{" "}
                  {selectedModal.nasaId}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedModal(null)}
                className="rounded-full bg-surface-container-high px-4 py-2 text-xs font-semibold text-on-surface hover:opacity-80"
              >
                Zamknij
              </button>
            </div>

            {selectedModal.kind === "picture" ? (
              <div className="flex flex-col gap-4">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={selectedModal.imageUrl}
                  alt={selectedModal.alt}
                  loading="lazy"
                  className="max-h-[55vh] w-full rounded-2xl object-contain bg-surface-container-high"
                />
                {selectedModal.caption && (
                  <p className="text-sm leading-6 text-on-surface-variant">
                    {selectedModal.caption}
                  </p>
                )}
              </div>
            ) : (
              <p className="whitespace-pre-line text-sm leading-7 text-on-surface-variant sm:text-base">
                {selectedModal.body || "Brak pełnej treści artykułu."}
              </p>
            )}
          </div>
        </div>
      )}
    </main>
  );
}
