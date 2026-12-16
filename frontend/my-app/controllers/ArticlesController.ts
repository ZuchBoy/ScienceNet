import {
  ArticleApiClient,
  type Article,
  type ArticleDraft,
} from "@/models/ArticleApiClient";

export interface ArticleRepository {
  listArticles(): Promise<Article[]>;
  getArticle(articleId: string): Promise<Article>;
  createArticle(draft: ArticleDraft): Promise<Article>;
  updateArticle(articleId: string, draft: ArticleDraft): Promise<Article>;
  deleteArticle(articleId: string): Promise<void>;
}

export type ArticleFieldErrors = Partial<
  Record<keyof ArticleDraft, string>
>;

export class ArticlesController {
  private static instance: ArticlesController | null = null;

  public constructor(
    private readonly repository: ArticleRepository = ArticleApiClient.getInstance()
  ) {}

  public static getInstance(): ArticlesController {
    if (ArticlesController.instance === null) {
      ArticlesController.instance = new ArticlesController();
    }
    return ArticlesController.instance;
  }

  public listArticles(): Promise<Article[]> {
    return this.repository.listArticles();
  }

  public getArticle(articleId: string): Promise<Article> {
    return this.repository.getArticle(articleId);
  }

  public createArticle(draft: ArticleDraft): Promise<Article> {
    return this.repository.createArticle(draft);
  }

  public updateArticle(
    articleId: string,
    draft: ArticleDraft
  ): Promise<Article> {
    return this.repository.updateArticle(articleId, draft);
  }

  public deleteArticle(articleId: string): Promise<void> {
    return this.repository.deleteArticle(articleId);
  }

  public validateArticle(draft: ArticleDraft): ArticleFieldErrors {
    const errors: ArticleFieldErrors = {};
    if (!draft.title.trim()) {
      errors.title = "Podaj tytuł artykułu.";
    }
    if (!draft.content.trim()) {
      errors.content = "Podaj treść artykułu.";
    }
    return errors;
  }
}
