# C# Async & EF Core Pitfalls Reference

| Issue | Anti-Pattern | Fix |
| :--- | :--- | :--- |
| Sync-over-async | `var x = GetAsync().Result;` | `var x = await GetAsync(ct);` |
| Captive DI | `Singleton` taking `AppDbContext` | Inject `IServiceScopeFactory` or `IDbContextFactory<AppDbContext>` |
| Socket exhaustion | `using var c = new HttpClient();` | Typed/named client via `IHttpClientFactory` |
| EF N+1 | Accessing lazy nav property inside `foreach` | Explicit `.Select(x => new Dto(...))` or `.Include()` |
