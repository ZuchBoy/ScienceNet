import { describe, expect, it } from "vitest";
import {
  NasaArticleEntry,
  NasaMediaEntry,
  NasaMediaFactory,
  NasaPictureEntry,
  type RawNasaItem,
} from "@/models/NasaMediaEntry";

describe("NasaMediaEntry polymorphism & NasaMediaFactory", () => {
  it("returns the same Singleton factory instance", () => {
    const first = NasaMediaFactory.getInstance();
    const second = NasaMediaFactory.getInstance();

    expect(first).toBe(second);
  });

  it("creates polymorphic article and picture entries from a NASA item with image", () => {
    const longDescription = "A".repeat(200);
    const rawItems: RawNasaItem[] = [
      {
        data: [
          {
            nasa_id: "PIA00001",
            title: "Supernova Remnant",
            description: longDescription,
            date_created: "2024-05-01T00:00:00Z",
            center: "JPL",
            media_type: "image",
          },
        ],
        links: [
          { href: "https://images-assets.nasa.gov/other.jpg", rel: "alternate" },
          { href: "https://images-assets.nasa.gov/supernova.jpg", rel: "preview" },
        ],
      },
    ];

    const entries = NasaMediaFactory.getInstance().createEntries(rawItems);

    expect(entries).toHaveLength(2);
    const [article, picture] = entries;

    expect(article.id).toBe("article-PIA00001-0");
    expect(picture.id).toBe("picture-PIA00001-0");

    expect(article).toBeInstanceOf(NasaMediaEntry);
    expect(article).toBeInstanceOf(NasaArticleEntry);
    expect(article.getKind()).toBe("article");
    expect(article.getBadgeLabel()).toBe("Artykuł");
    expect(article.getActionLabel()).toBe("Czytaj artykuł");
    expect(article.getPreviewText().length).toBeLessThan(longDescription.length);
    expect(article.getPreviewText().endsWith("...")).toBe(true);
    expect(article.getThumbnailUrl()).toBeNull();
    expect(article.getModalPayload()).toEqual({
      kind: "article",
      title: "Supernova Remnant",
      body: longDescription,
      dateCreated: "2024-05-01T00:00:00Z",
      center: "JPL",
      nasaId: "PIA00001",
    });

    expect(picture).toBeInstanceOf(NasaMediaEntry);
    expect(picture).toBeInstanceOf(NasaPictureEntry);
    expect(picture.getKind()).toBe("picture");
    expect(picture.getBadgeLabel()).toBe("Zdjęcie");
    expect(picture.getActionLabel()).toBe("Zobacz zdjęcie");
    expect(picture.getPreviewText()).toBe("JPL • 2024-05-01");
    expect(picture.getThumbnailUrl()).toBe(
      "https://images-assets.nasa.gov/supernova.jpg"
    );
    expect(picture.getModalPayload()).toEqual({
      kind: "picture",
      title: "Supernova Remnant",
      imageUrl: "https://images-assets.nasa.gov/supernova.jpg",
      caption: longDescription,
      alt: "Supernova Remnant",
      dateCreated: "2024-05-01T00:00:00Z",
      center: "JPL",
      nasaId: "PIA00001",
    });
  });

  it("creates only an article entry when links are missing and uses safe fallbacks", () => {
    const rawItems: RawNasaItem[] = [
      {
        data: [
          {
            nasa_id: "",
            title: "Short Article",
            description: "Brief summary",
            date_created: "",
            center: "",
            media_type: "audio",
          },
        ],
      },
      {
        data: [],
      },
      {},
    ];

    const entries = NasaMediaFactory.getInstance().createEntries(rawItems);

    expect(entries).toHaveLength(1);
    const article = entries[0];
    expect(article).toBeInstanceOf(NasaArticleEntry);
    expect(article.getPreviewText()).toBe("Brief summary");
    expect(article.getModalPayload()).toEqual({
      kind: "article",
      title: "Short Article",
      body: "Brief summary",
      dateCreated: "Brak daty",
      center: "NASA",
      nasaId: "item-0",
    });
  });

  it("provides fallback text when title and description are missing and handles exact max length", () => {
    const exactMaxDescription = "B".repeat(140);
    const rawItems: RawNasaItem[] = [
      {
        data: [
          {
            nasa_id: "ID-2",
          },
        ],
        links: [{ href: "https://example.com/pic.jpg", rel: "alternate" }],
      },
      {
        data: [
          {
            nasa_id: "ID-3",
            title: "Exact Length",
            description: exactMaxDescription,
          },
        ],
        links: [],
      },
    ];

    const entries = NasaMediaFactory.getInstance().createEntries(rawItems);
    expect(entries).toHaveLength(3);
    expect(entries[0].title).toBe("Bez tytułu");
    expect(entries[0].getPreviewText()).toBe("Brak opisu artykułu.");
    expect(entries[1].getPreviewText()).toBe("NASA • Brak daty");
    expect(entries[2].getPreviewText()).toBe(exactMaxDescription);
  });
});
