export function repoUrl(repo: string): string {
  return repo.split("/").length === 3 ? `https://${repo}` : `${import.meta.env.VITE_GITHUB_URL}/${repo}`;
}
