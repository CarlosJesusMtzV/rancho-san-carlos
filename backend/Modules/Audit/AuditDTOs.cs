namespace TecNM.Api.Modules.Audit;

/// <summary>Un campo que cambió: Before vacío en un alta y After vacío en una baja.</summary>
public sealed record AuditChange(string Field, string? Before, string? After);

public sealed record AuditItem(
    long Id,
    DateTime ChangedAt,
    string Table,
    string TableLabel,
    long? RecordId,
    string Action,
    int? UserId,
    string UserName,
    IReadOnlyList<AuditChange> Changes);

public sealed record AuditTable(string Name, string Label);

public sealed record AuditPage(int Total, int Page, int PageSize, IReadOnlyList<AuditItem> Items, IReadOnlyList<AuditTable> Tables);
