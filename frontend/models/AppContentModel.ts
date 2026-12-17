import type {
  ContentRepository,
  NavItem,
  TechnologiesContent,
} from "./contentTypes";

const HOME_ROUTE = "/";
const TECHNOLOGIES_ROUTE = "/technologies";
const ARTICLES_ROUTE = "/articles";

const HOME_LABEL = "Strona główna";
const TECHNOLOGIES_LABEL = "Technologie";
const ARTICLES_LABEL = "Artykuły";

/**
 * Singleton repository storing static application content in Polish UI copy
 * behind English identifiers, keys, and routes.
 */
export class AppContentModel implements ContentRepository {
  private static instance: AppContentModel | null = null;

  private readonly navItems: readonly NavItem[] = [
    { href: HOME_ROUTE, label: HOME_LABEL },
    { href: ARTICLES_ROUTE, label: ARTICLES_LABEL },
    { href: TECHNOLOGIES_ROUTE, label: TECHNOLOGIES_LABEL },
  ];

  private readonly technologiesContent: TechnologiesContent = {
    header: {
      badge: "Stack technologiczny",
      title: "Użyte technologie",
      backHref: HOME_ROUTE,
      backLabel: HOME_LABEL,
    },
    categories: [
      {
        name: "Frontend",
        items: [
          {
            name: "Next.js 16.4.6",
            role: "Routing i renderowanie",
            description:
              "App Router obsługuje strony ScienceNet, wspólny layout i nawigację.",
          },
          {
            name: "React 19.3.0",
            role: "Interfejs użytkownika",
            description:
              "Komponenty React budują przeglądarkę artykułów i zdjęć NASA, formularze i widoki artykułów.",
          },
          {
            name: "TypeScript",
            role: "Typowanie",
            description:
              "Typy opisują modele NASA, kontrakty API oraz dane przekazywane między widokami i kontrolerami.",
          },
          {
            name: "Tailwind CSS 4.3.3",
            role: "Stylowanie",
            description:
              "Klasy utility i plugin Turbopack służą do stylowania stron oraz komponentów.",
          },
          {
            name: "Material Design 3",
            role: "System wizualny",
            description:
              "Własne zmienne tonalne, powierzchnie i komponenty CSS zapewniają spójny wygląd inspirowany Material Design 3.",
          },
        ],
      },
      {
        name: "Backend",
        items: [
          {
            name: "Python",
            role: "Język backendu",
            description:
              "Backendowe kontrolery, modele i integracje usług są zaimplementowane w Pythonie.",
          },
          {
            name: "FastAPI",
            role: "HTTP API",
            description:
              "Udostępnia wyszukiwanie NASA, obsługę artykułów i odpowiedź strumieniową NDJSON.",
          },
          {
            name: "Pydantic",
            role: "Walidacja danych",
            description:
              "Waliduje modele artykułów oraz ustawienia backendu.",
          },
          {
            name: "HTTPX",
            role: "Klient HTTP",
            description:
              "Asynchronicznie komunikuje backend z NASA Image and Video Library API oraz Groq API.",
          },
        ],
      },
      {
        name: "Baza danych",
        items: [
          {
            name: "MongoDB",
            role: "Trwałe przechowywanie",
            description:
              "Przechowuje artykuły, zsynchronizowane materiały NASA oraz dzienny cache wyszukiwania.",
          },
        ],
      },
      {
        name: "Zewnętrzne API i usługi",
        items: [
          {
            name: "NASA Image and Video Library API",
            role: "Wyszukiwanie materiałów",
            description:
              "Dostarcza wyniki wyszukiwania zdjęć i materiałów NASA używane przez przeglądarkę.",
          },
          {
            name: "Groq API",
            role: "Tłumaczenie AI",
            description:
              "Tłumaczy tytuły i opisy anglojęzycznych wyników NASA na język polski w konfigurowanych partiach.",
          },
        ],
      },
      {
        name: "Testy i jakość kodu",
        items: [
          {
            name: "pytest",
            role: "Testy backendu",
            description:
              "Uruchamia testy jednostkowe i integracyjne backendu.",
          },
          {
            name: "Vitest",
            role: "Testy frontendowe",
            description:
              "Uruchamia testy jednostkowe i integracyjne widoków oraz kontrolerów.",
          },
          {
            name: "Playwright",
            role: "Testy end-to-end",
            description:
              "Sprawdza nawigację, przeglądarkę NASA i przepływy zarządzania artykułami w przeglądarce.",
          },
          {
            name: "Black",
            role: "Formatowanie Pythona",
            description:
              "Formatuje kod backendu według konfiguracji projektu.",
          },
          {
            name: "Flake8",
            role: "Lintowanie Pythona",
            description:
              "Sprawdza backend pod kątem reguł stylu i typowych problemów.",
          },
          {
            name: "ESLint",
            role: "Lintowanie frontendu",
            description:
              "Weryfikuje kod TypeScript i React z konfiguracją Next.js.",
          },
        ],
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

  public getTechnologiesContent(): TechnologiesContent {
    return this.technologiesContent;
  }
}
