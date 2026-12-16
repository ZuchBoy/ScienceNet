"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  ArticlesController,
  type ArticleFieldErrors,
} from "@/controllers/ArticlesController";
import type { Article, ArticleDraft } from "@/models/ArticleApiClient";

interface ArticleManagementViewProps {
  readonly controller?: ArticlesController;
}

const EMPTY_DRAFT: ArticleDraft = { title: "", content: "" };

function getErrorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Wystąpił nieoczekiwany błąd.";
}

export function ArticleManagementView({
  controller = ArticlesController.getInstance(),
}: ArticleManagementViewProps) {
  const [articles, setArticles] = useState<readonly Article[]>([]);
  const [draft, setDraft] = useState<ArticleDraft>(EMPTY_DRAFT);
  const [fieldErrors, setFieldErrors] = useState<ArticleFieldErrors>({});
  const [editingArticleId, setEditingArticleId] = useState<string | null>(null);
  const [viewingTitle, setViewingTitle] = useState<string | null>(null);
  const [viewingArticle, setViewingArticle] = useState<Article | null>(null);
  const [viewingError, setViewingError] = useState<string | null>(null);
  const [viewingLoading, setViewingLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [deletingArticleId, setDeletingArticleId] = useState<string | null>(null);
  const [reloadCount, setReloadCount] = useState(0);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    async function loadArticles() {
      setLoading(true);
      setLoadError(null);
      try {
        const results = await controller.listArticles();
        if (active) {
          setArticles(results);
        }
      } catch (error) {
        if (active) {
          setLoadError(getErrorMessage(error));
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    void loadArticles();
    return () => {
      active = false;
    };
  }, [controller, reloadCount]);

  function resetForm() {
    setDraft(EMPTY_DRAFT);
    setEditingArticleId(null);
    setFieldErrors({});
  }

  function handleEdit(article: Article) {
    setDraft({ title: article.title, content: article.content });
    setEditingArticleId(article.id);
    setFieldErrors({});
    setActionError(null);
    setStatusMessage(null);
  }

  async function handleView(article: Article) {
    setViewingTitle(article.title);
    setViewingArticle(null);
    setViewingError(null);
    setViewingLoading(true);
    try {
      setViewingArticle(await controller.getArticle(article.id));
    } catch (error) {
      setViewingError(getErrorMessage(error));
    } finally {
      setViewingLoading(false);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setActionError(null);
    setStatusMessage(null);

    const errors = controller.validateArticle(draft);
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) {
      return;
    }

    const submittedDraft = { title: draft.title.trim(), content: draft.content };
    setSaving(true);
    try {
      if (editingArticleId) {
        const updatedArticle = await controller.updateArticle(
          editingArticleId,
          submittedDraft
        );
        setArticles((current) =>
          current.map((article) =>
            article.id === updatedArticle.id ? updatedArticle : article
          )
        );
        setStatusMessage("Artykuł został zaktualizowany.");
      } else {
        const createdArticle = await controller.createArticle(submittedDraft);
        setArticles((current) => [...current, createdArticle]);
        setStatusMessage("Artykuł został dodany.");
      }
      resetForm();
    } catch (error) {
      setActionError(getErrorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(article: Article) {
    setActionError(null);
    setStatusMessage(null);
    setDeletingArticleId(article.id);
    try {
      await controller.deleteArticle(article.id);
      setArticles((current) =>
        current.filter((item) => item.id !== article.id)
      );
      if (editingArticleId === article.id) {
        resetForm();
      }
      setStatusMessage("Artykuł został usunięty.");
    } catch (error) {
      setActionError(getErrorMessage(error));
    } finally {
      setDeletingArticleId(null);
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-8 px-6 py-12 sm:py-16">
      <section className="md-card-elevated rounded-[28px] p-8 sm:p-10">
        <span className="inline-flex items-center gap-2 rounded-full bg-secondary-container px-3.5 py-1.5 text-xs font-semibold text-on-secondary-container">
          Zarządzanie treścią
        </span>
        <h1 className="mt-4 text-3xl font-semibold tracking-tight text-on-surface sm:text-4xl">
          Moje artykuły
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-6 text-on-surface-variant sm:text-base">
          Twórz i edytuj własne artykuły. Są przechowywane oddzielnie od treści
          pobieranych z NASA.
        </p>

        <form onSubmit={handleSubmit} className="mt-8 flex flex-col gap-5">
          <div>
            <label
              htmlFor="article-title"
              className="mb-2 block text-sm font-medium text-on-surface"
            >
              Tytuł artykułu
            </label>
            <input
              id="article-title"
              type="text"
              value={draft.title}
              onChange={(event) =>
                setDraft((current) => ({ ...current, title: event.target.value }))
              }
              aria-invalid={Boolean(fieldErrors.title)}
              aria-describedby={fieldErrors.title ? "article-title-error" : undefined}
              required
              className="w-full rounded-2xl border border-outline-strong bg-surface-container-low px-4 py-3 text-sm text-on-surface outline-none transition focus:border-primary"
            />
            {fieldErrors.title && (
              <p
                id="article-title-error"
                className="mt-1 text-sm text-on-primary-container"
              >
                {fieldErrors.title}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="article-content"
              className="mb-2 block text-sm font-medium text-on-surface"
            >
              Treść artykułu
            </label>
            <textarea
              id="article-content"
              value={draft.content}
              onChange={(event) =>
                setDraft((current) => ({ ...current, content: event.target.value }))
              }
              aria-invalid={Boolean(fieldErrors.content)}
              aria-describedby={
                fieldErrors.content ? "article-content-error" : undefined
              }
              rows={6}
              required
              className="w-full resize-y rounded-2xl border border-outline-strong bg-surface-container-low px-4 py-3 text-sm leading-6 text-on-surface outline-none transition focus:border-primary"
            />
            {fieldErrors.content && (
              <p
                id="article-content-error"
                className="mt-1 text-sm text-on-primary-container"
              >
                {fieldErrors.content}
              </p>
            )}
          </div>

          {actionError && (
            <p
              role="alert"
              className="rounded-2xl bg-primary-container px-4 py-3 text-sm font-medium text-on-primary-container"
            >
              {actionError}
            </p>
          )}
          {statusMessage && (
            <p role="status" className="text-sm font-medium text-on-surface">
              {statusMessage}
            </p>
          )}

          <div className="flex flex-wrap gap-3">
            <button
              type="submit"
              disabled={saving}
              className="rounded-full bg-primary px-6 py-3 text-sm font-semibold text-on-primary transition hover:opacity-90 disabled:opacity-50"
            >
              {saving
                ? "Zapisywanie..."
                : editingArticleId
                  ? "Zapisz zmiany"
                  : "Dodaj artykuł"}
            </button>
            {editingArticleId && (
              <button
                type="button"
                onClick={resetForm}
                disabled={saving}
                className="rounded-full border border-outline-strong px-5 py-3 text-sm font-semibold text-on-surface transition hover:bg-surface-container-high"
              >
                Anuluj edycję
              </button>
            )}
          </div>
        </form>
      </section>

      <section aria-label="Lista artykułów" className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl font-semibold text-on-surface">Zapisane artykuły</h2>
          {loadError && (
            <button
              type="button"
              onClick={() => setReloadCount((current) => current + 1)}
              className="rounded-full bg-primary-container px-4 py-2 text-sm font-semibold text-on-primary-container hover:opacity-90"
            >
              Spróbuj ponownie
            </button>
          )}
        </div>

        {loading && (
          <p role="status" className="text-sm text-on-surface-variant">
            Ładowanie artykułów...
          </p>
        )}
        {loadError && (
          <p
            role="alert"
            className="rounded-2xl bg-primary-container px-4 py-3 text-sm font-medium text-on-primary-container"
          >
            {loadError}
          </p>
        )}
        {!loading && !loadError && articles.length === 0 && (
          <p className="md-card rounded-3xl p-6 text-sm text-on-surface-variant">
            Nie masz jeszcze żadnych artykułów.
          </p>
        )}
        {!loading &&
          !loadError &&
          articles.map((article) => (
            <article
              key={article.id}
              className="md-card flex flex-col gap-4 rounded-3xl p-6"
            >
              <div>
                <h3 className="text-lg font-semibold text-on-surface">
                  {article.title}
                </h3>
                <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-on-surface-variant">
                  {article.content}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => void handleView(article)}
                  aria-label={`Zobacz artykuł: ${article.title}`}
                  className="rounded-full bg-secondary-container px-4 py-2 text-xs font-semibold text-on-secondary-container transition hover:opacity-90"
                >
                  Zobacz
                </button>
                <button
                  type="button"
                  onClick={() => handleEdit(article)}
                  disabled={saving || deletingArticleId !== null}
                  aria-label={`Edytuj artykuł: ${article.title}`}
                  className="rounded-full bg-primary-container px-4 py-2 text-xs font-semibold text-on-primary-container transition hover:opacity-90 disabled:opacity-50"
                >
                  Edytuj
                </button>
                <button
                  type="button"
                  onClick={() => void handleDelete(article)}
                  disabled={deletingArticleId !== null}
                  aria-label={`Usuń artykuł: ${article.title}`}
                  className="rounded-full border border-outline-strong px-4 py-2 text-xs font-semibold text-on-surface transition hover:bg-surface-container-high disabled:opacity-50"
                >
                  {deletingArticleId === article.id ? "Usuwanie..." : "Usuń"}
                </button>
              </div>
            </article>
          ))}
      </section>

      {viewingTitle && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="view-article-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs"
        >
          <section className="md-card-elevated max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-[28px] p-6 sm:p-8">
            <div className="mb-4 flex items-start justify-between gap-4">
              <h2
                id="view-article-title"
                className="text-xl font-semibold text-on-surface sm:text-2xl"
              >
                {viewingArticle?.title ?? viewingTitle}
              </h2>
              <button
                type="button"
                onClick={() => {
                  setViewingTitle(null);
                  setViewingArticle(null);
                  setViewingError(null);
                }}
                className="rounded-full bg-surface-container-high px-4 py-2 text-xs font-semibold text-on-surface hover:opacity-80"
              >
                Zamknij
              </button>
            </div>
            {viewingLoading && (
              <p role="status" className="text-sm text-on-surface-variant">
                Ładowanie artykułu...
              </p>
            )}
            {viewingError && (
              <p
                role="alert"
                className="rounded-2xl bg-primary-container px-4 py-3 text-sm font-medium text-on-primary-container"
              >
                {viewingError}
              </p>
            )}
            {viewingArticle && (
              <p className="whitespace-pre-wrap text-sm leading-7 text-on-surface-variant sm:text-base">
                {viewingArticle.content}
              </p>
            )}
          </section>
        </div>
      )}
    </main>
  );
}
