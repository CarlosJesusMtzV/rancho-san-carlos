namespace TecNM.Api.Core.Entities;

/// <summary>
/// Renglón de la bitácora (audit_log). Lo escriben los triggers de la base en cada alta, cambio y baja;
/// la aplicación solo lo lee. OldData/NewData son JSON con las columnas (en un cambio, solo las que cambiaron).
/// </summary>
public sealed class AuditLogEntry
{
    public const string Insert = "insert";
    public const string Update = "update";
    public const string Delete = "delete";
    public const string Restore = "restore";

    public long Id { get; set; }
    public string TableName { get; set; } = string.Empty;
    public long? RecordId { get; set; }
    public string Action { get; set; } = string.Empty;
    public int? UserId { get; set; }
    public DateTime ChangedAt { get; set; }
    public string? OldData { get; set; }
    public string? NewData { get; set; }
}
