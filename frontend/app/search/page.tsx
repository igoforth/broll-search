import { SearchClient } from "./search-client";

export default function SearchPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Semantic Search</h1>

      <SearchClient />
    </div>
  );
}
