"use client";

import { useEffect, useState, type FormEvent } from "react";
import { NasaExplorerController } from "@/controllers/NasaExplorerController";
import type {
  MediaFilter,
  MediaModalPayload,
  NasaMediaEntry,
} from "@/models/NasaMediaEntry";

interface NasaExplorerViewProps {
  readonly controller?: NasaExplorerController;
}

const FILTER_OPTIONS: readonly { readonly value: MediaFilter; readonly label: string }[] = [
  { value: "all", label: "Wszystkie" },
  { value: "article", label: "Artykuły" },
  { value: "picture", label: "Zdjęcia" },
];

export function NasaExplorerView({
  controller = NasaExplorerController.getInstance(),
}: NasaExplorerViewProps) {
  const [backendStatus, setBackendStatus] = useState<string>("Łączenie z API...");
  const [query, setQuery] = useState<string>("Supernova");
  const [entries, setEntries] = useState<readonly NasaMediaEntry[]>([]);
  const [filter, setFilter] = useState<MediaFilter>("all");
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedModal, setSelectedModal] = useState<MediaModalPayload | null>(null);

  useEffect(() => {
    let active = true;

    async function loadInitial() {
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

      setLoading(true);
      try {
        const results = await controller.searchMedia("Supernova");
        if (active) {
          setEntries(results);
        }
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Nie udało się pobrać danych."
          );
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    loadInitial();
    return () => {
      active = false;
    };
  }, [controller]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const results = await controller.searchMedia(query);
      setEntries(results);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Wystąpił błąd wyszukiwania."
      );
    } finally {
      setLoading(false);
    }
  }

  const visibleEntries = controller.filterEntries(entries, filter);

  return (
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-8 px-6 py-12 sm:py-16">
      <section className="md-card-elevated rounded-[28px] p-8 sm:p-10">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <span className="inline-flex items-center gap-2 rounded-full bg-secondary-container px-3.5 py-1.5 text-xs font-semibold text-on-secondary-container">
            <span className="h-2 w-2 rounded-full bg-current" />
            NASA Explorer • FastAPI
          </span>
          <span className="rounded-full bg-surface-container-high px-3.5 py-1 text-xs font-medium text-on-surface-variant">
            {backendStatus}
          </span>
        </div>

        <h1 className="text-3xl font-semibold tracking-tight text-on-surface sm:text-4xl">
          Eksplorator artykułów i zdjęć{" "}
          <span className="text-primary">NASA</span>
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-6 text-on-surface-variant sm:text-base">
          Przeglądaj artykuły naukowe oraz zdjęcia z biblioteki NASA w jednym
          wspólnym szablonie opartym na polimorfizmie.
        </p>

        <form onSubmit={handleSubmit} className="mt-6 flex flex-col gap-3 sm:flex-row">
          <input
            type="search"
            aria-label="Szukaj w NASA"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="np. Supernova, Nebula, Mars..."
            className="flex-1 rounded-full border border-outline-strong bg-surface-container-low px-5 py-3 text-sm text-on-surface outline-none transition focus:border-primary"
          />
          <button
            type="submit"
            disabled={loading}
            className="rounded-full bg-primary px-6 py-3 text-sm font-semibold text-on-primary transition hover:opacity-90 disabled:opacity-50"
          >
            {loading ? "Szukanie..." : "Szukaj"}
          </button>
        </form>

        <div className="mt-5 flex flex-wrap gap-2" role="group" aria-label="Filtr typu">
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
        {visibleEntries.map((entry) => {
          const thumbnailUrl = entry.getThumbnailUrl();
          return (
            <article
              key={entry.id}
              className="md-card flex flex-col justify-between gap-4 rounded-3xl p-6"
            >
              <div className="flex flex-col gap-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded-full bg-secondary-container px-3 py-1 text-xs font-semibold text-on-secondary-container">
                    {entry.getBadgeLabel()}
                  </span>
                  <span className="font-mono text-xs text-on-surface-variant">
                    {entry.nasaId}
                  </span>
                </div>

                {thumbnailUrl && (
                  <div className="overflow-hidden rounded-2xl bg-surface-container-high">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={thumbnailUrl}
                      alt={entry.title}
                      className="h-44 w-full object-cover"
                    />
                  </div>
                )}

                <h2 className="text-lg font-semibold text-on-surface">
                  {entry.title}
                </h2>
                <p className="text-sm leading-6 text-on-surface-variant">
                  {entry.getPreviewText()}
                </p>
              </div>

              <button
                type="button"
                onClick={() => setSelectedModal(entry.getModalPayload())}
                className="self-start rounded-full bg-primary-container px-4 py-2 text-xs font-semibold text-on-primary-container transition hover:opacity-90"
              >
                {entry.getActionLabel()}
              </button>
            </article>
          );
        })}
      </section>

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
