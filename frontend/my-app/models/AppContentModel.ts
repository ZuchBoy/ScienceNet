import type {
  AboutContent,
  ContentRepository,
  HomeContent,
  NavItem,
  TechnologiesContent,
} from "./contentTypes";

const HOME_ROUTE = "/";
const ABOUT_ROUTE = "/about";
const TECHNOLOGIES_ROUTE = "/technologies";
const NASA_ROUTE = "/nasa";
const ARTICLES_ROUTE = "/articles";

const HOME_LABEL = "Strona główna";
const ABOUT_LABEL = "O mnie";
const TECHNOLOGIES_LABEL = "Technologie";
const NASA_LABEL = "NASA";
const ARTICLES_LABEL = "Artykuły";

/**
 * Singleton repository storing static application content in Polish UI copy
 * behind English identifiers, keys, and routes.
 */
export class AppContentModel implements ContentRepository {
  private static instance: AppContentModel | null = null;

  private readonly navItems: readonly NavItem[] = [
    { href: HOME_ROUTE, label: HOME_LABEL },
    { href: ABOUT_ROUTE, label: ABOUT_LABEL },
    { href: TECHNOLOGIES_ROUTE, label: TECHNOLOGIES_LABEL },
    { href: NASA_ROUTE, label: NASA_LABEL },
    { href: ARTICLES_ROUTE, label: ARTICLES_LABEL },
  ];

  private readonly homeContent: HomeContent = {
    hero: {
      badge: "Material You • Next.js",
      titlePrefix: "Nowoczesny interfejs w stylu",
      titleAccent: "Material Design",
      descriptionLead:
        "Przejrzysta paleta tonalna, karty z subtelną głębią oraz płynna nawigacja pomiędzy stroną główną i podstroną",
      routeHint: ABOUT_ROUTE,
      descriptionTail: ".",
      actions: [
        {
          href: ABOUT_ROUTE,
          label: ABOUT_LABEL,
          variant: "primary",
          external: false,
        },
        {
          href: "https://nextjs.org/docs",
          label: "Dokumentacja Next.js",
          variant: "tonal",
          external: true,
        },
        {
          href: "https://vercel.com/templates?framework=next.js",
          label: "Szablony",
          variant: "outlined",
          external: true,
        },
      ],
    },
    highlights: [
      {
        icon: "/window.svg",
        alt: "Ikona interfejsu",
        title: "Material Design 3",
        description:
          "Tonalne powierzchnie, wyraźna hierarchia typografii i automatyczne wsparcie dla trybu jasnego oraz ciemnego.",
      },
      {
        icon: "/globe.svg",
        alt: "Ikona sieci",
        title: "Szybka nawigacja",
        description:
          "Przejścia między podstronami działają płynnie po stronie klienta bez przeładowywania całej aplikacji.",
      },
      {
        icon: "/file.svg",
        alt: "Ikona kodu",
        title: "Gotowe pod rozbudowę",
        description:
          "Przejrzysta struktura Next.js App Router ułatwia dodawanie kolejnych widoków i integrację z backendem.",
      },
    ],
  };

  private readonly aboutContent: AboutContent = {
    header: {
      badge: "Podstrona informacyjna",
      title: ABOUT_LABEL,
      backHref: HOME_ROUTE,
      backLabel: HOME_LABEL,
    },
    monogram: "OM",
    aboutCardTitle: "O tej sekcji",
    aboutDescriptionLead: "To dedykowana podstrona",
    aboutRouteCode: ABOUT_ROUTE,
    aboutDescriptionTail:
      "utworzona w App Routerze Next.js, korzystająca ze wspólnego paska nawigacji i spójnego motywu Material Design 3.",
    stackCardTitle: TECHNOLOGIES_LABEL,
    stackChips: [
      "Next.js 16",
      "React 19",
      "TypeScript",
      "Tailwind CSS v4",
      "Material Design 3",
    ],
  };

  private readonly technologiesContent: TechnologiesContent = {
    header: {
      badge: "Stack technologiczny",
      title: "Użyte technologie",
      backHref: HOME_ROUTE,
      backLabel: HOME_LABEL,
    },
    frameworks: [
      {
        name: "Next.js 16",
        badge: "Full-stack / App Router",
        description:
          "Framework webowy oparty na Reactcie, który odpowiada za routing między podstronami, renderowanie po stronie serwera i optymalizację całej aplikacji.",
      },
      {
        name: "React 19",
        badge: "Interfejs użytkownika",
        description:
          "Biblioteka do budowania interfejsu użytkownika z komponentów serwerowych oraz klienckich, stanowiąca fundament wszystkich widoków aplikacji.",
      },
      {
        name: "Tailwind CSS 4",
        badge: "Stylowanie / Material 3",
        description:
          "Framework CSS typu utility-first, który w połączeniu ze zmiennymi motywów pozwala tworzyć spójny wygląd w stylu Material Design 3 bezpośrednio w komponentach.",
      },
    ],
  };

  private constructor() {}

  public static getInstance(): AppContentModel {
    if (AppContentModel.instance === null) {
      AppContentModel.instance = new AppContentModel();
    }
    return AppContentModel.instance;
  }

  public getNavItems(): readonly NavItem[] {
    return this.navItems;
  }

  public getHomeContent(): HomeContent {
    return this.homeContent;
  }

  public getAboutContent(): AboutContent {
    return this.aboutContent;
  }

  public getTechnologiesContent(): TechnologiesContent {
    return this.technologiesContent;
  }
}
