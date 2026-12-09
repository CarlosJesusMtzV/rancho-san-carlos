using Microsoft.EntityFrameworkCore;
using TecNM.Api.Core;
using TecNM.Api.Core.Entities;
using TecNM.Api.Core.Errors;
using TecNM.Api.Data;

namespace TecNM.Api.Modules.Attendance;

/// <summary>
/// Asistencia del ganado bovino: cada vez que se le echa alimento se pasa lista y se anota quiénes vinieron.
/// Sirve para notar a tiempo un animal que no ha llegado (enfermo, atorado o perdido).
/// </summary>
public sealed class AttendanceService(TecNMDbContext db)
{
    public const int PageSize = 20;
    private const int MaxAnimals = 1000;
    private const int HistorySize = 12;

    public async Task<AttendancePage> ListAsync(int page, CancellationToken cancellationToken)
    {
        if (page < 1)
        {
            throw ApiException.BadRequest("La página empieza en 1.");
        }

        var total = await db.AttendanceChecks.CountAsync(cancellationToken);
        var items = await db.AttendanceChecks.AsNoTracking()
            .OrderByDescending(check => check.CheckDate)
            .Skip((page - 1) * PageSize).Take(PageSize)
            .Select(check => new AttendanceSummary(check.Id, check.CheckDate, check.Feed, check.Notes,
                check.Entries.Count(entry => entry.Present), check.Entries.Count(entry => !entry.Present)))
            .ToListAsync(cancellationToken);
        return new AttendancePage(total, page, PageSize, items);
    }

    public async Task<AttendanceDetail> GetAsync(int id, CancellationToken cancellationToken)
    {
        var check = await db.AttendanceChecks.AsNoTracking().FirstOrDefaultAsync(item => item.Id == id, cancellationToken)
            ?? throw ApiException.NotFound("El pase de lista no existe.");
        var animals = await db.AttendanceEntries.AsNoTracking()
            // IgnoreQueryFilters vale para toda la consulta: el filtro de bajas de las entradas va explícito.
            .IgnoreQueryFilters()
            .Where(entry => entry.AttendanceCheckId == id && entry.DeletedAt == null)
            .Join(db.Animals, entry => entry.AnimalId, animal => animal.Id, (entry, animal) =>
                new AttendanceAnimal(animal.Id, animal.VisualTag, animal.Name, animal.Markings, entry.Present,
                    animal.DeletedAt == null && animal.LifecycleStatus == AnimalLifecycle.Active))
            .ToListAsync(cancellationToken);
        animals = animals.OrderBy(animal => animal.Present).ThenBy(animal => animal.VisualTag, StringComparer.OrdinalIgnoreCase).ToList();
        return new AttendanceDetail(check.Id, check.CheckDate, check.Feed, check.Notes, animals.Count(item => item.Present),
            animals.Count(item => !item.Present), animals);
    }

    public async Task<AttendanceDetail> CreateAsync(SaveAttendanceRequest request, CancellationToken cancellationToken)
    {
        var (date, marks) = await ValidateAsync(request, null, cancellationToken);
        var check = new AttendanceCheck { CheckDate = date, Feed = Text(request.Feed), Notes = Text(request.Notes) };
        check.Entries.AddRange(marks.Select(mark => new AttendanceEntry { AnimalId = mark.AnimalId, Present = mark.Present }));
        db.AttendanceChecks.Add(check);
        await db.SaveChangesAsync(cancellationToken);
        return await GetAsync(check.Id, cancellationToken);
    }

    public async Task<AttendanceDetail> UpdateAsync(int id, SaveAttendanceRequest request, CancellationToken cancellationToken)
    {
        var check = await db.AttendanceChecks.FirstOrDefaultAsync(item => item.Id == id, cancellationToken)
            ?? throw ApiException.NotFound("El pase de lista no existe.");
        var (date, marks) = await ValidateAsync(request, id, cancellationToken);
        check.CheckDate = date;
        check.Feed = Text(request.Feed);
        check.Notes = Text(request.Notes);

        // Se corrige en su lugar: los que ya estaban cambian de «vino» a «faltó» o al revés, los nuevos se agregan
        // (o se recuperan si se habían quitado) y los que ya no vienen en la lista se quitan.
        var entries = await db.AttendanceEntries.IgnoreQueryFilters().Where(entry => entry.AttendanceCheckId == id).ToListAsync(cancellationToken);
        var wanted = marks.ToDictionary(mark => mark.AnimalId, mark => mark.Present);
        foreach (var entry in entries)
        {
            if (wanted.Remove(entry.AnimalId, out var present))
            {
                entry.Present = present;
                entry.DeletedAt = null;
                entry.DeletedBy = null;
                entry.Status = 1;
            }
            else if (entry.DeletedAt is null)
            {
                entry.DeletedAt = DateTime.UtcNow;
                entry.Status = 0;
            }
        }

        db.AttendanceEntries.AddRange(wanted.Select(pair => new AttendanceEntry { AttendanceCheckId = id, AnimalId = pair.Key, Present = pair.Value }));
        await db.SaveChangesAsync(cancellationToken);
        return await GetAsync(id, cancellationToken);
    }

    public async Task DeleteAsync(int id, CancellationToken cancellationToken)
    {
        var check = await db.AttendanceChecks.FirstOrDefaultAsync(item => item.Id == id, cancellationToken)
            ?? throw ApiException.NotFound("El pase de lista no existe.");
        check.DeletedAt = DateTime.UtcNow;
        check.Status = 0;
        await db.SaveChangesAsync(cancellationToken);
    }

    /// <summary>
    /// Bovinos activos que faltaron en el último pase de lista en el que aparecen, con cuántas veces seguidas
    /// llevan faltando y la última vez que vinieron. Los que más faltan van primero.
    /// </summary>
    public async Task<IReadOnlyList<MissingAnimal>> MissingAsync(CancellationToken cancellationToken)
    {
        var marks = await (
                from entry in db.AttendanceEntries.AsNoTracking()
                join check in db.AttendanceChecks on entry.AttendanceCheckId equals check.Id
                join animal in db.Animals on entry.AnimalId equals animal.Id
                where animal.LifecycleStatus == AnimalLifecycle.Active
                select new { entry.AnimalId, animal.VisualTag, animal.Name, check.CheckDate, entry.Present })
            .ToListAsync(cancellationToken);

        var missing = new List<MissingAnimal>();
        foreach (var group in marks.GroupBy(mark => mark.AnimalId))
        {
            var ordered = group.OrderByDescending(mark => mark.CheckDate).ToList();
            var absences = ordered.TakeWhile(mark => !mark.Present).Count();
            if (absences > 0)
            {
                var first = ordered[0];
                missing.Add(new MissingAnimal(first.AnimalId, first.VisualTag, first.Name, absences,
                    ordered.FirstOrDefault(mark => mark.Present)?.CheckDate));
            }
        }

        return missing.OrderByDescending(item => item.Absences).ThenBy(item => item.VisualTag, StringComparer.OrdinalIgnoreCase).ToList();
    }

    /// <summary>Los últimos pases de lista de un animal, del más reciente al más viejo.</summary>
    public async Task<IReadOnlyList<AnimalAttendanceItem>> ForAnimalAsync(int animalId, CancellationToken cancellationToken)
    {
        if (!await db.Animals.AnyAsync(animal => animal.Id == animalId, cancellationToken))
        {
            throw ApiException.NotFound("El animal no existe.");
        }

        return await db.AttendanceEntries.AsNoTracking()
            .Where(entry => entry.AnimalId == animalId)
            .Join(db.AttendanceChecks, entry => entry.AttendanceCheckId, check => check.Id,
                (entry, check) => new { check.Id, check.CheckDate, entry.Present })
            .OrderByDescending(item => item.CheckDate)
            .Take(HistorySize)
            .Select(item => new AnimalAttendanceItem(item.Id, item.CheckDate, item.Present))
            .ToListAsync(cancellationToken);
    }

    private async Task<(DateOnly Date, List<AttendanceMark> Marks)> ValidateAsync(SaveAttendanceRequest request, int? id, CancellationToken cancellationToken)
    {
        var date = request.CheckDate ?? throw ApiException.BadRequest("La fecha es obligatoria.");
        if (date > RanchClock.Today)
        {
            throw ApiException.BadRequest("La fecha no puede ser futura.");
        }

        if (request.Feed?.Trim().Length > 255 || request.Notes?.Trim().Length > 255)
        {
            throw ApiException.BadRequest("El alimento y las notas admiten hasta 255 caracteres.");
        }

        var marks = request.Animals?.ToList() ?? [];
        if (marks.Count == 0)
        {
            throw ApiException.BadRequest("Marca al menos un animal.");
        }

        if (marks.Count > MaxAnimals)
        {
            throw ApiException.BadRequest($"Máximo {MaxAnimals} animales por pase de lista.");
        }

        if (marks.Select(mark => mark.AnimalId).Distinct().Count() != marks.Count)
        {
            throw ApiException.BadRequest("Un animal viene dos veces en la lista.");
        }

        if (await db.AttendanceChecks.AnyAsync(check => check.CheckDate == date && check.Id != id, cancellationToken))
        {
            throw ApiException.Conflict($"Ya hay un pase de lista del {date:dd/MM/yyyy}; ábrelo para corregirlo.");
        }

        var ids = marks.Select(mark => mark.AnimalId).ToList();
        var animals = await db.Animals.AsNoTracking().Where(animal => ids.Contains(animal.Id))
            .Select(animal => new { animal.Id, animal.VisualTag, animal.SpeciesId, animal.LifecycleStatus, animal.ExitDate })
            .ToListAsync(cancellationToken);
        if (animals.Count != ids.Count)
        {
            throw ApiException.NotFound("Alguno de los animales no existe.");
        }

        if (animals.FirstOrDefault(animal => animal.SpeciesId != Species.CattleId) is { } goat)
        {
            throw ApiException.Unprocessable($"{goat.VisualTag} no es bovino: la asistencia es solo del ganado bovino.");
        }

        // Un animal que ya salió del hato puede seguir en una lista de antes de su baja, pero no en una posterior.
        if (animals.FirstOrDefault(animal => animal.ExitDate is { } exit && exit < date) is { } gone)
        {
            throw ApiException.Unprocessable($"{gone.VisualTag} salió del hato el {gone.ExitDate:dd/MM/yyyy}; no puede estar en un pase de lista posterior.");
        }

        return (date, marks);
    }

    private static string? Text(string? value) => string.IsNullOrWhiteSpace(value) ? null : value.Trim();
}
