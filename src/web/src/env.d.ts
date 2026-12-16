interface ImportMetaEnv {
  readonly VITE_API_BASE: string;
  readonly VITE_TELEGRAM_URL: string;
  readonly VITE_TELEGRAM_SCRIPT: string;
  readonly VITE_GITHUB_URL: string;
  readonly VITE_MODULE_URL: string;
  readonly VITE_READ_TIMEOUT: string;
  readonly VITE_WRITE_TIMEOUT: string;
}

interface Window {
  __early?: Record<string, Promise<{ status: number; body: unknown } | null>>;
}
