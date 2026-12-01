using Microsoft.EntityFrameworkCore;
using TecNM.Api.Core;
using TecNM.Api.Core.Entities;
using TecNM.Api.Core.Errors;
using TecNM.Api.Data;

namespace TecNM.Api.Modules.Reproduction;

/// <summary>Partos. No hay empadre ni diagnóstico de preñez: en agostadero no se sabe con certeza.</summary>
public sealed class ReproductionService(TecNMDbContext db)
{
    private const int MaxOffspring = 6;

    /// <summary>Partos con filtros: madre exacta, búsqueda por arete o nombre de la madre, especie y raza de la madre, y fechas.</summary>
    public async Task<IReadOnlyList<BirthItem>> ListBirthsAsync(
        int? damId, DateOnly? from, DateOnly? to, CancellationToken cancellationToken, string? q = null, short? speciesId = null, int? breedId = null)
    {
        if (from > to)
        {
            throw ApiException.BadRequest("La fecha inicial no puede ser posterior a la final.");
        }

        var births = db.BirthEvents.AsQueryable();
        if (damId is { } dam)
        {
            births = births.Where(birth => birth.DamId == dam);
        }

        if (TextInput.Clean(q) is { } term)
        {
            var pattern = $"%{term.ToLower()}%";
            births = births.Where(birth => EF.Functions.Like(birth.Dam.VisualTag.ToLower(), pattern)
                || (birth.Dam.Name != null && EF.Functions.Like(birth.Dam.Name.ToLower(), pattern))
                || (birth.Dam.OfficialTag != null && EF.Functions.Like(birth.Dam.OfficialTag, pattern)));
        }

        if (speciesId is { } species)
        {
            births = births.Where(birth => birth.Dam.SpeciesId == species);
        }

        if (breedId is { } breed)
        {
            births = births.Where(birth => birth.Dam.BreedId == breed);
        }

        if (from is { } start)
        {
            births = births.Where(birth => birth.BirthDate >= start);
        }

        if (to is { } end)
        {
            births = births.Where(birth => birth.BirthDate <= end);
        }

        return await LoadBirthsAsync(births, cancellationToken);
    }

    public async Task<BirthItem> CreateBirthAsync(CreateBirthRequest request, CancellationToken cancellationToken)
    {
        var birthDate = request.BirthDate ?? throw ApiException.BadRequest("Indica la fecha del parto.");
        var stillborn = request.StillbornCount ?? 0;
        var offspring = request.Offspring ?? [];
        var complications = TextInput.Clean(request.Complications);
        if (stillborn < 0 || offspring.Count + stillborn is 0 or > MaxOffspring)
        {
            throw ApiException.BadRequest($"Un parto tiene de 1 a {MaxOffspring} crías entre vivas y muertas.");
        }

        if (complications?.Length > 255)
        {
            throw ApiException.BadRequest("Las complicaciones admiten hasta 255 caracteres.");
        }

        if (birthDate > RanchClock.Today)
        {
            throw ApiException.Unprocessable("La fecha del parto no puede ser futura.");
        }

        var dam = await db.Animals.AsNoTracking().FirstOrDefaultAsync(animal => animal.Id == request.DamId, cancellationToken)
            ?? throw ApiException.NotFound("La madre no existe.");
        if (dam.Sex != "F")
        {
            throw ApiException.Unprocessable($"{dam.VisualTag} no es hembra.");
        }

        if (dam.LifecycleStatus != AnimalLifecycle.Active)
        {
            throw ApiException.Conflict($"{dam.VisualTag} ya no está activa en el hato.");
        }

        if (dam.BirthDate is { } damBirth && birthDate <= damBirth)
        {
            throw ApiException.Unprocessable("La fecha del parto debe ser posterior al nacimiento de la madre.");
        }

        int? sireId = null;
        if (request.SireId is { } requestedSire)
        {
            var sire = await db.Animals.AsNoTracking()
                .Where(animal => animal.Id == requestedSire)
                .Select(animal => new { animal.Id, animal.VisualTag, animal.SpeciesId, animal.Sex, animal.BirthDate })
                .FirstOrDefaultAsync(cancellationToken)
                ?? throw ApiException.NotFound("El padre no existe.");
            if (sire.Sex != "M")
            {
                throw ApiException.Unprocessable($"{sire.VisualTag} no es macho.");
            }

            if (sire.SpeciesId != dam.SpeciesId)
            {
                throw ApiException.Unprocessable($"{sire.VisualTag} no es de la misma especie que la madre.");
            }

            if (sire.BirthDate is { } sireBirth && birthDate <= sireBirth)
            {
                throw ApiException.Unprocessable($"La fecha del parto debe ser posterior al nacimiento de {sire.VisualTag}.");
            }

            sireId = sire.Id;
        }

        var birth = new BirthEvent
        {
            DamId = dam.Id,
            SireId = sireId,
            BirthDate = birthDate,
            OffspringCount = (short)offspring.Count,
            StillbornCount = stillborn,
            Complications = complications,
        };

        var tags = new HashSet<string>();
        foreach (var (input, index) in offspring.Select((input, index) => (input, index + 1)))
        {
            birth.Offspring.Add(await BuildOffspringAsync(input, index, dam, sireId, birthDate, tags, cancellationToken));
        }

        // Una sola llamada: el parto y sus crías se guardan juntos o nada.

        db.BirthEvents.Add(birth);
        await db.SaveChangesAsync(cancellationToken);
        return (await LoadBirthsAsync(db.BirthEvents.Where(item => item.Id == birth.Id), cancellationToken)).Single();
    }

    private async Task<Animal> BuildOffspringAsync(
        OffspringInput input, int index, Animal dam, int? sireId, DateOnly birthDate, HashSet<string> tags, CancellationToken cancellationToken)
    {
        var label = $"Cría {index}";
        var visualTag = TextInput.CleanCode(input.VisualTag) ?? throw ApiException.BadRequest($"{label}: escribe su arete visual.");
        var officialTag = TextInput.CleanCode(input.OfficialTag);
        if (visualTag.Length > 30 || officialTag?.Length > 30)
        {
            throw ApiException.BadRequest($"{label}: los aretes admiten hasta 30 caracteres.");
        }

        var sex = TextInput.Clean(input.Sex)?.ToUpperInvariant();
        if (sex is not ("M" or "F"))
        {
            throw ApiException.BadRequest($"{label}: indica si es macho o hembra.");
        }

        if (input.BirthWeightKg is { } weight && (weight is < 0.1m or > 100m || !TextInput.HasTwoDecimalsAtMost(weight)))
        {
            throw ApiException.Unprocessable($"{label}: el peso al nacer va de 0.1 a 100 kg con dos decimales.");
        }

        if (!tags.Add(visualTag) || (officialTag is not null && !tags.Add($"#{officialTag}")))
        {
            throw ApiException.Conflict($"{label}: el arete se repite en este parto.");
        }

        if (await db.Animals.IgnoreQueryFilters().AnyAsync(animal => animal.VisualTag == visualTag, cancellationToken))
        {
            throw ApiException.Conflict($"{label}: ya existe un animal con el arete visual {visualTag}.");
        }

        if (officialTag is not null && await db.Animals.IgnoreQueryFilters().AnyAsync(animal => animal.OfficialTag == officialTag, cancellationToken))
        {
            throw ApiException.Conflict($"{label}: ya existe un animal con el arete oficial {officialTag}.");
        }

        var breedId = input.BreedId ?? dam.BreedId;
        if (input.BreedId is not null && !await db.Breeds.AnyAsync(breed => breed.Id == breedId && breed.SpeciesId == dam.SpeciesId, cancellationToken))
        {
            throw ApiException.Unprocessable($"{label}: la raza no corresponde a la especie de la madre.");
        }

        var lotId = input.LotId ?? dam.LotId;
        if (input.LotId is not null && !await db.AnimalLots.AnyAsync(lot => lot.Id == lotId && lot.SpeciesId == dam.SpeciesId, cancellationToken))
        {
            throw ApiException.Unprocessable($"{label}: la situación no corresponde a la especie de la madre.");
        }

        return new Animal
        {
            VisualTag = visualTag,
            OfficialTag = officialTag,
            SpeciesId = dam.SpeciesId,
            BreedId = breedId,
            LotId = lotId,
            Sex = sex,
            BirthDate = birthDate,
            ProductionStage = dam.SpeciesId == Species.CattleId ? "calf" : "kid",
            Origin = AnimalOrigins.BornOnRanch,
            BirthWeightKg = input.BirthWeightKg,
            SireId = sireId,
            DamId = dam.Id,
        };
    }

    // ------------------------------------------------------------------ Lectura

    private static async Task<List<BirthItem>> LoadBirthsAsync(IQueryable<BirthEvent> query, CancellationToken cancellationToken)
    {
        var births = await query.AsNoTracking()
            .Include(birth => birth.Dam).ThenInclude(dam => dam.Breed)
            .Include(birth => birth.Sire)
            .Include(birth => birth.Offspring)
            .OrderByDescending(birth => birth.BirthDate).ThenByDescending(birth => birth.Id)
            .AsSplitQuery()
            .ToListAsync(cancellationToken);

        return births.Select(birth => new BirthItem(
                birth.Id,
                birth.DamId,
                birth.Dam.VisualTag,
                birth.Dam.SpeciesId,
                birth.SireId,
                birth.Sire?.VisualTag,
                birth.Sire?.Name,
                birth.BirthDate,
                birth.OffspringCount,
                birth.StillbornCount,
                birth.Complications,
                birth.Offspring
                    .OrderBy(animal => animal.VisualTag)
                    .Select(animal => new OffspringItem(animal.Id, animal.VisualTag, animal.Sex, animal.BirthWeightKg))
                    .ToList(),
                birth.Dam.Name,
                birth.Dam.Breed.Name))
            .ToList();
    }
}
