import { describe, expect, it, vi } from "vitest";
import { NasaApiClient } from "@/models/NasaApiClient";

describe("NasaApiClient", () => {
  it("returns the same Singleton instance on repeated calls", () => {
    const first = NasaApiClient.getInstance();
    const second = NasaApiClient.getInstance();

    expect(first).toBeInstanceOf(NasaApiClient);
    expect(first).toBe(second);
  });

  it("uses default base URL and global fetch on the singleton instance", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ message: "Welcome to FastAPI" }), {
          status: 200,
        })
      );

    try {
      const client = new NasaApiClient();
      const result = await client.fetchWelcome();
      expect(fetchSpy).toHaveBeenCalledWith("http://127.0.0.1:8000/");
      expect(result).toEqual({ message: "Welcome to FastAPI" });
    } finally {
      fetchSpy.mockRestore();
    }
  });

  it("fetches welcome message from backend root endpoint", async () => {
    const calls: string[] = [];
    const mockFetch: typeof fetch = async (input) => {
      calls.push(String(input));
      return new Response(JSON.stringify({ message: "Welcome to FastAPI" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    };

    const client = new NasaApiClient("http://127.0.0.1:8000", mockFetch);
    const result = await client.fetchWelcome();

    expect(calls).toEqual(["http://127.0.0.1:8000/"]);
    expect(result).toEqual({ message: "Welcome to FastAPI" });
  });

  it("searches NASA data via backend /search endpoint with encoded query", async () => {
    const calls: string[] = [];
    const payload = { collection: { items: [] } };
    const mockFetch: typeof fetch = async (input) => {
      calls.push(String(input));
      return new Response(JSON.stringify(payload), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    };

    const client = new NasaApiClient("http://127.0.0.1:8000", mockFetch);
    const result = await client.search("Supernova 1987A");

    expect(calls).toEqual([
      "http://127.0.0.1:8000/search?q=Supernova%201987A",
    ]);
    expect(result).toEqual(payload);
  });

  it("throws descriptive error when backend returns non-ok response", async () => {
    const mockFetch: typeof fetch = async () =>
      new Response(JSON.stringify({ detail: "Bad gateway" }), {
        status: 502,
      });

    const client = new NasaApiClient("http://127.0.0.1:8000", mockFetch);

    await expect(client.fetchWelcome()).rejects.toThrow("Błąd HTTP: 502");
    await expect(client.search("Supernova")).rejects.toThrow("Błąd HTTP: 502");
  });
});
