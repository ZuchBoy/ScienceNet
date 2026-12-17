export type ActionVariant = "primary" | "tonal" | "outlined";

export interface NavItem {
  readonly href: string;
  readonly label: string;
}

export interface PageHeaderContent {
  readonly badge: string;
  readonly title: string;
  readonly backHref: string;
  readonly backLabel: string;
}

export interface TechnologyItem {
  readonly name: string;
  readonly role: string;
  readonly description: string;
}

export interface TechnologyCategory {
  readonly name: string;
  readonly items: readonly TechnologyItem[];
}

export interface TechnologiesContent {
  readonly header: PageHeaderContent;
  readonly categories: readonly TechnologyCategory[];
}

export interface ContentRepository {
  getNavItems(): readonly NavItem[];
  getTechnologiesContent(): TechnologiesContent;
}
