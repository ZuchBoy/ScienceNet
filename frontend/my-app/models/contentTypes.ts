export type ActionVariant = "primary" | "tonal" | "outlined";

export interface NavItem {
  readonly href: string;
  readonly label: string;
}

export interface ActionLink {
  readonly href: string;
  readonly label: string;
  readonly variant: ActionVariant;
  readonly external: boolean;
}

export interface HighlightCardData {
  readonly icon: string;
  readonly alt: string;
  readonly title: string;
  readonly description: string;
}

export interface HeroContent {
  readonly badge: string;
  readonly titlePrefix: string;
  readonly titleAccent: string;
  readonly descriptionLead: string;
  readonly routeHint: string;
  readonly descriptionTail: string;
  readonly actions: readonly ActionLink[];
}

export interface HomeContent {
  readonly hero: HeroContent;
  readonly highlights: readonly HighlightCardData[];
}

export interface PageHeaderContent {
  readonly badge: string;
  readonly title: string;
  readonly backHref: string;
  readonly backLabel: string;
}

export interface AboutContent {
  readonly header: PageHeaderContent;
  readonly monogram: string;
  readonly aboutCardTitle: string;
  readonly aboutDescriptionLead: string;
  readonly aboutRouteCode: string;
  readonly aboutDescriptionTail: string;
  readonly stackCardTitle: string;
  readonly stackChips: readonly string[];
}

export interface FrameworkItem {
  readonly name: string;
  readonly badge: string;
  readonly description: string;
}

export interface TechnologiesContent {
  readonly header: PageHeaderContent;
  readonly frameworks: readonly FrameworkItem[];
}

export interface ContentRepository {
  getNavItems(): readonly NavItem[];
  getHomeContent(): HomeContent;
  getAboutContent(): AboutContent;
  getTechnologiesContent(): TechnologiesContent;
}
