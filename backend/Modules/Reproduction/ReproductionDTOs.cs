namespace TecNM.Api.Modules.Reproduction;

public sealed record OffspringItem(int AnimalId, string VisualTag, string Sex, decimal? BirthWeightKg);

public sealed record BirthItem(
    int Id,
    int DamId,
    string DamTag,
    short SpeciesId,
    int? SireId,
    string? SireTag,
    string? SireName,
    DateOnly BirthDate,
    short OffspringCount,
    short StillbornCount,
    string? Complications,
    IReadOnlyList<OffspringItem> Offspring,
    string? DamName = null,
    string? DamBreedName = null);

public sealed record OffspringInput(string? VisualTag, string? OfficialTag, string? Sex, decimal? BirthWeightKg, int? BreedId, int? LotId);

public sealed record CreateBirthRequest(
    int DamId,
    DateOnly? BirthDate,
    short? StillbornCount,
    string? Complications,
    IReadOnlyList<OffspringInput>? Offspring,
    int? SireId = null);
