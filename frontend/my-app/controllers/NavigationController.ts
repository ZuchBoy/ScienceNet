import { AppContentModel } from "@/models/AppContentModel";
import type { ContentRepository, NavItem } from "@/models/contentTypes";

/**
 * Singleton controller managing navigation links and active route evaluation.
 */
export class NavigationController {
  private static instance: NavigationController | null = null;

  public constructor(
    private readonly repository: ContentRepository = AppContentModel.getInstance()
  ) {}

  public static getInstance(): NavigationController {
    if (NavigationController.instance === null) {
      NavigationController.instance = new NavigationController();
    }
    return NavigationController.instance;
  }

  public getNavItems(): readonly NavItem[] {
    return this.repository.getNavItems();
  }

  public isActiveRoute(pathname: string, targetHref: string): boolean {
    return (
      pathname === targetHref ||
      (targetHref !== "/" && pathname.startsWith(`${targetHref}/`))
    );
  }
}
