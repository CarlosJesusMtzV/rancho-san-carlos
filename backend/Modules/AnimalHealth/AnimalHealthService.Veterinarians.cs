using Microsoft.EntityFrameworkCore;
using TecNM.Api.Core;
using TecNM.Api.Core.Entities;
using TecNM.Api.Core.Errors;

namespace TecNM.Api.Modules.AnimalHealth;

/// <summary>Catálogo de veterinarios y elección de quién vino a la visita.</summary>
public sealed partial class AnimalHealthService
{
    public async Task<IReadOnlyList<VeterinarianItem>> ListVeterinariansAsync(bool includeInactive, CancellationToken cancellationToken)
    {
        var vets = db.Veterinarians.AsNoTracking();
        if (!includeInactive)
        {
            vets = vets.Where(vet => vet.Active);
        }

        var stats = await db.VetVisits.AsNoTracking()
            .GroupBy(visit => visit.VeterinarianId)
            .Select(group => new { Id = group.Key, Count = group.Count(), Last = group.Max(visit => visit.VisitDate) })
            .ToDictionaryAsync(item => item.Id, cancellationToken);
        var list = await vets.ToListAsync(cancellationToken);
        return list
            .Select(vet => new VeterinarianItem(vet.Id, vet.FullName, vet.Phone, vet.Notes, vet.Active,
                stats.TryGetValue(vet.Id, out var stat) ? stat.Count : 0, stats.TryGetValue(vet.Id, out var last) ? last.Last : null))
            // Los activos primero; entre ellos, el que más ha venido.
            .OrderByDescending(vet => vet.Active).ThenByDescending(vet => vet.VisitCount).ThenByDescending(vet => vet.LastVisit).ThenBy(vet => vet.FullName)
            .ToList();
    }

    public async Task<VeterinarianItem> CreateVeterinarianAsync(VeterinarianInput input, CancellationToken cancellationToken)
    {
        var vet = new Veterinarian();
        await ApplyVeterinarianInputAsync(vet, input, cancellationToken);
        db.Veterinarians.Add(vet);
        await db.SaveChangesAsync(cancellationToken);
        return (await ListVeterinariansAsync(true, cancellationToken)).First(item => item.Id == vet.Id);
    }

    public async Task<VeterinarianItem> UpdateVeterinarianAsync(int id, VeterinarianInput input, CancellationToken cancellationToken)
    {
        var vet = await db.Veterinarians.FirstOrDefaultAsync(item => item.Id == id, cancellationToken)
            ?? throw ApiException.NotFound("El veterinario no existe.");
        await ApplyVeterinarianInputAsync(vet, input, cancellationToken);
        await db.SaveChangesAsync(cancellationToken);
        return (await ListVeterinariansAsync(true, cancellationToken)).First(item => item.Id == vet.Id);
    }

    private async Task ApplyVeterinarianInputAsync(Veterinarian vet, VeterinarianInput input, CancellationToken cancellationToken)
    {
        var name = CleanVetName(input.FullName);
        var phone = TextInput.Clean(input.Phone);
        var notes = TextInput.Clean(input.Notes);
        if (phone?.Length > 20)
        {
            throw ApiException.BadRequest("El teléfono admite hasta 20 caracteres.");
        }

        if (notes?.Length > 255)
        {
            throw ApiException.BadRequest("Las notas admiten hasta 255 caracteres.");
        }

        var lower = name.ToLower();
        if (await db.Veterinarians.IgnoreQueryFilters().AnyAsync(item => item.Id != vet.Id && item.FullName.ToLower() == lower, cancellationToken))
        {
            throw ApiException.Conflict($"Ya está en la lista un veterinario llamado {name}.");
        }

        vet.FullName = name;
        vet.Phone = phone;
        vet.Notes = notes;
        vet.Active = input.Active ?? vet.Active;
    }

    /// <summary>Quién vino a la visita: uno de la lista, o «Otro» por nombre (si no está, se agrega a la lista).</summary>
    private async Task ApplyVeterinarianAsync(VetVisit visit, VetVisitInput input, CancellationToken cancellationToken)
    {
        if (input.VeterinarianId is { } id)
        {
            var vet = await db.Veterinarians.FirstOrDefaultAsync(item => item.Id == id, cancellationToken)
                ?? throw ApiException.NotFound("El veterinario no existe.");
            if (!vet.Active && vet.Id != visit.VeterinarianId)
            {
                throw ApiException.Unprocessable($"{vet.FullName} está dado de baja; elige otro o vuelve a darlo de alta.");
            }

            visit.Veterinarian = vet;
            visit.VeterinarianId = vet.Id;
            return;
        }

        var name = CleanVetName(input.VetName);
        var lower = name.ToLower();
        var existing = await db.Veterinarians.FirstOrDefaultAsync(item => item.FullName.ToLower() == lower, cancellationToken);
        if (existing is null)
        {
            existing = new Veterinarian { FullName = name };
            db.Veterinarians.Add(existing);
        }
        else if (!existing.Active)
        {
            existing.Active = true; // Volvió a venir.
        }

        visit.Veterinarian = existing;
    }

    private static string CleanVetName(string? value)
    {
        var name = TextInput.Clean(value) ?? throw ApiException.BadRequest("Elige o escribe el veterinario que vino.");
        if (name.Length > 120)
        {
            throw ApiException.BadRequest("El nombre del veterinario admite hasta 120 caracteres.");
        }

        return name;
    }
}
