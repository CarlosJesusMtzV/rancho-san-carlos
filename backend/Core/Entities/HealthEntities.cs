namespace TecNM.Api.Core.Entities;

public sealed class SupplyType : AuditableEntity
{
    public int Id { get; set; }
    public string Name { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
}

public static class SupplyCategories
{
    public const string Medicine = "medicine";
    public const string Vaccine = "vaccine";
}

/// <summary>Insumo. En sanidad funciona como catálogo de medicamentos, sin existencias.</summary>
public sealed class Supply : AuditableEntity
{
    public int Id { get; set; }
    public int SupplyTypeId { get; set; }
    public string CommercialName { get; set; } = string.Empty;
    public string? ActiveIngredient { get; set; }
    public short DefaultMilkWithdrawalDays { get; set; }
    public short DefaultMeatWithdrawalDays { get; set; }
    /// <summary>Cómo viene el envase, ej. «Frasco de 500 ml».</summary>
    public string? PackageDescription { get; set; }

    public SupplyType SupplyType { get; set; } = null!;
}

/// <summary>Movimiento del almacén de medicamentos, en envases.</summary>
public sealed class SupplyMovement : AuditableEntity
{
    public const string Purchase = "purchase";
    public const string TakeOut = "take_out";
    public const string Finished = "finished";
    public const string AdjustIn = "adjust_in";
    public const string AdjustOut = "adjust_out";
    public static readonly string[] Types = [Purchase, TakeOut, Finished, AdjustIn, AdjustOut];

    public int Id { get; set; }
    public int SupplyId { get; set; }
    public DateOnly MovementDate { get; set; }
    public string MovementType { get; set; } = string.Empty;
    public short Quantity { get; set; }
    public decimal? UnitCost { get; set; }
    public string? Notes { get; set; }

    public Supply Supply { get; set; } = null!;
}

/// <summary>Fila de v_supply_stock: envases guardados y en uso.</summary>
public sealed class SupplyStock
{
    public int SupplyId { get; set; }
    public string CommercialName { get; set; } = string.Empty;
    public string? PackageDescription { get; set; }
    public long InStorage { get; set; }
    public long InUse { get; set; }
    public DateOnly? LastPurchaseDate { get; set; }
}

/// <summary>Veterinario externo; en cada visita se elige quién vino. De baja: Active = false (sus visitas se conservan).</summary>
public sealed class Veterinarian : AuditableEntity
{
    public int Id { get; set; }
    public string FullName { get; set; } = string.Empty;
    public string? Phone { get; set; }
    public string? Notes { get; set; }
    public bool Active { get; set; } = true;
}

public sealed class VetVisit : AuditableEntity
{
    public int Id { get; set; }
    public DateOnly VisitDate { get; set; }
    public int VeterinarianId { get; set; }
    public Veterinarian Veterinarian { get; set; } = null!;
    public decimal ServiceFee { get; set; }
    public decimal MedicationCost { get; set; }
    public string? Notes { get; set; }

    public List<HealthEvent> Events { get; set; } = [];
}

public sealed class HealthEvent : AuditableEntity
{
    public int Id { get; set; }
    public int AnimalId { get; set; }
    public DateOnly EventDate { get; set; }
    public string EventType { get; set; } = string.Empty;
    public string? Diagnosis { get; set; }
    public int? VetVisitId { get; set; }

    public Animal Animal { get; set; } = null!;
    public VetVisit? VetVisit { get; set; }
    public List<Treatment> Treatments { get; set; } = [];
}

public static class HealthEventTypes
{
    public const string Vaccination = "vaccination";
    public const string Deworming = "deworming";
    public const string Vitamins = "vitamins";

    public static readonly IReadOnlySet<string> All =
        new HashSet<string> { Vaccination, Deworming, Vitamins, "illness", "injury", "checkup", "other" };
}

public sealed class Treatment : AuditableEntity
{
    public int Id { get; set; }
    public int HealthEventId { get; set; }
    public int SupplyId { get; set; }
    public string Dose { get; set; } = string.Empty;
    public short MilkWithdrawalDays { get; set; }
    public short MeatWithdrawalDays { get; set; }

    public HealthEvent HealthEvent { get; set; } = null!;
    public Supply Supply { get; set; } = null!;
}

/// <summary>Fila de solo lectura de la vista v_active_withdrawals.</summary>
public sealed class ActiveWithdrawal
{
    public int AnimalId { get; set; }
    public string VisualTag { get; set; } = string.Empty;
    public short SpeciesId { get; set; }
    public DateOnly? MilkAllowedFrom { get; set; }
    public DateOnly? MeatAllowedFrom { get; set; }
}
