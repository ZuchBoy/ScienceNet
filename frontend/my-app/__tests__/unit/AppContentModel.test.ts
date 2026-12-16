import { describe, expect, it } from "vitest";
import { AppContentModel } from "@/models/AppContentModel";

function countSentences(text: string): number {
  const withoutTechDots = text.replace(/Next\.js/g, "Nextjs");
  return withoutTechDots
    .split(".")
    .map((part) => part.trim())
    .filter((part) => part.length > 0).length;
}

describe("AppContentModel", () => {
  it("returns the same Singleton instance on repeated calls", () => {
    const firstInstance = AppContentModel.getInstance();
    const secondInstance = AppContentModel.getInstance();

    expect(firstInstance).toBe(secondInstance);
  });

  it("provides navigation items with English routes and Polish labels", () => {
    const model = AppContentModel.getInstance();

    expect(model.getNavItems()).toEqual([
      { href: "/", label: "Strona główna" },
      { href: "/about", label: "O mnie" },
      { href: "/technologies", label: "Technologie" },
      { href: "/nasa", label: "NASA" },
      { href: "/articles", label: "Artykuły" },
    ]);
  });

  it("provides complete home page content with English routes and Polish UI text", () => {
    const model = AppContentModel.getInstance();
    const home = model.getHomeContent();

    expect(home).toEqual({
      hero: {
        badge: "Material You • Next.js",
        titlePrefix: "Nowoczesny interfejs w stylu",
        titleAccent: "Material Design",
        descriptionLead:
          "Przejrzysta paleta tonalna, karty z subtelną głębią oraz płynna nawigacja pomiędzy stroną główną i podstroną",
        routeHint: "/about",
        descriptionTail: ".",
        actions: [
          {
            href: "/about",
            label: "O mnie",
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
    });
  });

  it("provides about page content with Polish copy and stack chips", () => {
    const model = AppContentModel.getInstance();
    const about = model.getAboutContent();

    expect(about).toEqual({
      header: {
        badge: "Podstrona informacyjna",
        title: "O mnie",
        backHref: "/",
        backLabel: "Strona główna",
      },
      monogram: "OM",
      aboutCardTitle: "O tej sekcji",
      aboutDescriptionLead: "To dedykowana podstrona",
      aboutRouteCode: "/about",
      aboutDescriptionTail:
        "utworzona w App Routerze Next.js, korzystająca ze wspólnego paska nawigacji i spójnego motywu Material Design 3.",
      stackCardTitle: "Technologie",
      stackChips: [
        "Next.js 16",
        "React 19",
        "TypeScript",
        "Tailwind CSS v4",
        "Material Design 3",
      ],
    });
  });

  it("provides technologies content where every framework has a single-sentence description", () => {
    const model = AppContentModel.getInstance();
    const technologies = model.getTechnologiesContent();

    expect(technologies).toEqual({
      header: {
        badge: "Stack technologiczny",
        title: "Użyte technologie",
        backHref: "/",
        backLabel: "Strona główna",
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
    });

    for (const framework of technologies.frameworks) {
      expect(framework.description.endsWith(".")).toBe(true);
      expect(countSentences(framework.description)).toBe(1);
    }
  });
});
