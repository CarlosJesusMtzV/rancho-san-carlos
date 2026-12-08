namespace TecNM.Api.Modules.AnimalHealth;

public sealed record SupplyTypeItem(int Id, string Name, string Category);

public sealed record MedicationItem(
    int Id,
    int SupplyTypeId,
    string SupplyTypeName,
    string CommercialName,
    string? ActiveIngredient,
    short DefaultMilkWithdrawalDays,
    short DefaultMeatWithdrawalDays,
    string? PackageDescription = null,
    int InStorage = 0,
    int InUse = 0);

/// <summary>Movimiento del almacén: purchase (compra, entra), take_out (se saca al lugar de trabajo), finished (se acabó el que estaba en uso), adjust_in / adjust_out (corrección del conteo).</summary>
public sealed record SupplyMovementItem(int Id, int SupplyId, string MedicationName, DateOnly MovementDate, string MovementType, int Quantity, decimal? UnitCost, string? Notes);

public sealed record SupplyMovementInput(DateOnly? MovementDate, string? MovementType, short? Quantity, decimal? UnitCost, string? Notes);

public sealed record HealthCatalog(IReadOnlyList<SupplyTypeItem> SupplyTypes, IReadOnlyList<MedicationItem> Medications);

public sealed record TreatmentItem(int Id, int SupplyId, string MedicationName, string Dose, short MilkWithdrawalDays, short MeatWithdrawalDays);

public sealed record HealthEventItem(
    int Id,
    int AnimalId,
    string VisualTag,
    short SpeciesId,
    DateOnly EventDate,
    string EventType,
    string? Diagnosis,
    int? VetVisitId,
    string? VetName,
    IReadOnlyList<TreatmentItem> Treatments,
    DateOnly? MilkAllowedFrom,
    DateOnly? MeatAllowedFrom);

public sealed record HealthEventPage(IReadOnlyList<HealthEventItem> Items, int Total, int Page, int PageSize);

public sealed record CreatedEvents(int Created, IReadOnlyList<HealthEventItem> Events);

public sealed record VetVisitSummary(
    int Id,
    DateOnly VisitDate,
    int VeterinarianId,
    string VetName,
    decimal? ServiceFee,
    decimal? MedicationCost,
    decimal? Total,
    string? Notes,
    int EventCount,
    int AnimalCount);

public sealed record VetVisitDetail(
    int Id,
    DateOnly VisitDate,
    int VeterinarianId,
    string VetName,
    decimal? ServiceFee,
    decimal? MedicationCost,
    decimal? Total,
    string? Notes,
    int EventCount,
    int AnimalCount,
    IReadOnlyList<HealthEventItem> Events);

public sealed record ActiveWithdrawalItem(
    int AnimalId,
    string VisualTag,
    short SpeciesId,
    string? LotCode,
    DateOnly? MilkAllowedFrom,
    DateOnly? MeatAllowedFrom);

public sealed record MedicationInput(
    int SupplyTypeId,
    string? CommercialName,
    string? ActiveIngredient,
    short? DefaultMilkWithdrawalDays,
    short? DefaultMeatWithdrawalDays,
    string? PackageDescription = null);

/// <summary>
/// Lo que el veterinario hizo en la visita: a quién (animales elegidos, todos los activos de una situación con LotId
/// o todos los activos) y qué aplicó.
/// </summary>
public sealed record VisitAttentionInput(
    IReadOnlyList<int>? AnimalIds,
    bool? AllActive,
    short? SpeciesId,
    string? EventType,
    string? Diagnosis,
    IReadOnlyList<TreatmentInput>? Treatments,
    int? LotId = null);

/// <summary>Quién vino: VeterinarianId de la lista, o VetName («Otro») que se busca por nombre o se agrega a la lista.</summary>
public sealed record VetVisitInput(
    DateOnly? VisitDate,
    string? VetName,
    decimal? ServiceFee,
    decimal? MedicationCost,
    string? Notes,
    VisitAttentionInput? Attention = null,
    int? VeterinarianId = null);

public sealed record VeterinarianItem(int Id, string FullName, string? Phone, string? Notes, bool Active, int VisitCount, DateOnly? LastVisit);

public sealed record VeterinarianInput(string? FullName, string? Phone, string? Notes, bool? Active);

public sealed record TreatmentInput(int SupplyId, string? Dose, short? MilkWithdrawalDays, short? MeatWithdrawalDays);

public sealed record CreateEventsRequest(
    IReadOnlyList<int>? AnimalIds,
    int? LotId,
    DateOnly? EventDate,
    string? EventType,
    string? Diagnosis,
    int? VetVisitId,
    IReadOnlyList<TreatmentInput>? Treatments,
    bool? AllActive = null,
    short? SpeciesId = null);

public sealed class HealthEventQuery
{
    public int? AnimalId { get; init; }
    public int? LotId { get; init; }
    public int? VisitId { get; init; }
    public string? Type { get; init; }
    public DateOnly? From { get; init; }
    public DateOnly? To { get; init; }
    public int Page { get; init; } = 1;
    public int PageSize { get; init; } = 50;
}
