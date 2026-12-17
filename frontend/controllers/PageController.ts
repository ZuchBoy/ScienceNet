import { AppContentModel } from "@/models/AppContentModel";
import type { ContentRepository, TechnologiesContent } from "@/models/contentTypes";

/**
 * Singleton controller mediating between the content repository and page views.
 */
export class PageController {
  private static instance: PageController | null = null;

  public constructor(
    private readonly repository: ContentRepository = AppContentModel.getInstance()
  ) {}

  public static getInstance(): PageController {
    if (PageController.instance === null) {
      PageController.instance = new PageController();
    }
    return PageController.instance;
  }

  public getTechnologiesViewModel(): TechnologiesContent {
    return this.repository.getTechnologiesContent();
  }
}
