import type { Plugin } from "vite";
export function checkManifest(manifest: unknown, name: string): string[];
export function exportValidationPlugin(root?: string): Plugin;
