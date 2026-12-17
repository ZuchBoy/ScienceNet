export type NasaMediaKind = "article" | "picture";
export type MediaFilter = "all" | NasaMediaKind;

export interface RawNasaItemData {
  readonly nasa_id?: string;
  readonly title?: string;
  readonly description?: string;
  readonly date_created?: string;
  readonly center?: string;
  readonly media_type?: string;
}

export interface RawNasaLink {
  readonly href?: string;
  readonly rel?: string;
}

export interface RawNasaItem {
  readonly data?: readonly RawNasaItemData[];
  readonly links?: readonly RawNasaLink[];
}

export interface RawNasaSearchResponse {
  readonly collection?: {
    readonly items?: readonly RawNasaItem[];
    readonly metadata?: {
      readonly total_hits?: unknown;
    };
  };
}

export interface WelcomeResponse {
  readonly message: string;
}

export type MediaModalPayload =
  | {
      readonly kind: "article";
      readonly title: string;
      readonly body: string;
      readonly dateCreated: string;
      readonly center: string;
      readonly nasaId: string;
    }
  | {
      readonly kind: "picture";
      readonly title: string;
      readonly imageUrl: string;
      readonly caption: string;
      readonly alt: string;
      readonly dateCreated: string;
      readonly center: string;
      readonly nasaId: string;
    };

export interface NasaMediaEntryProps {
  readonly id: string;
  readonly nasaId: string;
  readonly title: string;
  readonly description: string;
  readonly dateCreated: string;
  readonly center: string;
}

const MAX_PREVIEW_LENGTH = 140;

/**
 * Abstract base class representing a polymorphic NASA media entry.
 */
export abstract class NasaMediaEntry {
  public readonly id: string;
  public readonly nasaId: string;
  public readonly title: string;
  public readonly description: string;
  public readonly dateCreated: string;
  public readonly center: string;

  protected constructor(props: NasaMediaEntryProps) {
    this.id = props.id;
    this.nasaId = props.nasaId;
    this.title = props.title;
    this.description = props.description;
    this.dateCreated = props.dateCreated;
    this.center = props.center;
  }

  public abstract getKind(): NasaMediaKind;
  public abstract getBadgeLabel(): string;
  public abstract getActionLabel(): string;
  public abstract getPreviewText(): string;
  public abstract getThumbnailUrl(): string | null;
  public abstract getModalPayload(): MediaModalPayload;
}

/**
 * Polymorphic entry representing a readable NASA article.
 */
export class NasaArticleEntry extends NasaMediaEntry {
  public constructor(props: NasaMediaEntryProps) {
    super(props);
  }

  public getKind(): NasaMediaKind {
    return "article";
  }

  public getBadgeLabel(): string {
    return "Artykuł";
  }

  public getActionLabel(): string {
    return "Czytaj artykuł";
  }

  public getPreviewText(): string {
    if (!this.description) {
      return "Brak opisu artykułu.";
    }
    if (this.description.length > MAX_PREVIEW_LENGTH) {
      return `${this.description.slice(0, MAX_PREVIEW_LENGTH)}...`;
    }
    return this.description;
  }

  public getThumbnailUrl(): string | null {
    return null;
  }

  public getModalPayload(): MediaModalPayload {
    return {
      kind: "article",
      title: this.title,
      body: this.description,
      dateCreated: this.dateCreated,
      center: this.center,
      nasaId: this.nasaId,
    };
  }
}

export interface NasaPictureEntryProps extends NasaMediaEntryProps {
  readonly imageUrl: string;
}

/**
 * Polymorphic entry representing a NASA picture viewable in a modal.
 */
export class NasaPictureEntry extends NasaMediaEntry {
  private readonly imageUrl: string;

  public constructor(props: NasaPictureEntryProps) {
    super(props);
    this.imageUrl = props.imageUrl;
  }

  public getKind(): NasaMediaKind {
    return "picture";
  }

  public getBadgeLabel(): string {
    return "Zdjęcie";
  }

  public getActionLabel(): string {
    return "Zobacz zdjęcie";
  }

  public getPreviewText(): string {
    return `${this.center} • ${this.dateCreated.slice(0, 10)}`;
  }

  public getThumbnailUrl(): string | null {
    return this.imageUrl;
  }

  public getModalPayload(): MediaModalPayload {
    return {
      kind: "picture",
      title: this.title,
      imageUrl: this.imageUrl,
      caption: this.description,
      alt: this.title,
      dateCreated: this.dateCreated,
      center: this.center,
      nasaId: this.nasaId,
    };
  }
}

/**
 * Singleton factory building polymorphic NasaMediaEntry instances from raw API items.
 */
export class NasaMediaFactory {
  private static instance: NasaMediaFactory | null = null;

  private constructor() {}

  public static getInstance(): NasaMediaFactory {
    if (NasaMediaFactory.instance === null) {
      NasaMediaFactory.instance = new NasaMediaFactory();
    }
    return NasaMediaFactory.instance;
  }

  public createEntries(items: readonly RawNasaItem[]): NasaMediaEntry[] {
    const entries: NasaMediaEntry[] = [];

    items.forEach((item, index) => {
      const metadata = item.data?.[0];
      if (!metadata) {
        return;
      }

      const nasaId = metadata.nasa_id || `item-${index}`;
      const baseProps: NasaMediaEntryProps = {
        id: `${nasaId}-${index}`,
        nasaId,
        title: metadata.title || "Bez tytułu",
        description: metadata.description || "",
        dateCreated: metadata.date_created || "Brak daty",
        center: metadata.center || "NASA",
      };

      entries.push(
        new NasaArticleEntry({
          ...baseProps,
          id: `article-${baseProps.id}`,
        })
      );

      const imageUrl =
        item.links?.find((link) => link.rel === "preview")?.href ??
        item.links?.[0]?.href ??
        null;

      if (imageUrl) {
        entries.push(
          new NasaPictureEntry({
            ...baseProps,
            id: `picture-${baseProps.id}`,
            imageUrl,
          })
        );
      }
    });

    return entries;
  }
}
