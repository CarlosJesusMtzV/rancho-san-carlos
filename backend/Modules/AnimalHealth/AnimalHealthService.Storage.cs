using Microsoft.EntityFrameworkCore;
using TecNM.Api.Core;
using TecNM.Api.Core.Entities;
using TecNM.Api.Core.Errors;

namespace TecNM.Api.Modules.AnimalHealth;

/// <summary>
/// Almacén de medicamentos por envase. Se compran y se guardan; uno se saca al lugar de trabajo del rancho
/// y, cuando se acaba, se saca otro. Guardados = comprados - sacados (± ajustes); en uso = sacados - terminados.
/// </summary>
public sealed partial class AnimalHealthService
{
    private const short MaxPackages = 500;

    public async Task<IReadOnlyList<SupplyMovementItem>> ListMovementsAsync(int? supplyId, CancellationToken cancellationToken)
    {
        var query = db.SupplyMovements.AsNoTracking().Where(movement => HealthCategories.Contains(movement.Supply.SupplyType.Category));
        if (supplyId is { } id)
        {
            query = query.Where(movement => movement.SupplyId == id);
        }

        return await query
            .OrderByDescending(movement => movement.MovementDate).ThenByDescending(movement => movement.Id)
            .Take(MaxPageSize)
            .Select(movement => new SupplyMovementItem(movement.Id, movement.SupplyId, movement.Supply.CommercialName, movement.MovementDate,
                movement.MovementType, movement.Quantity, movement.UnitCost, movement.Notes))
            .ToListAsync(cancellationToken);
    }

    public async Task<SupplyMovementItem> CreateMovementAsync(int supplyId, SupplyMovementInput input, CancellationToken cancellationToken)
    {
        var supply = await MedicationsQuery().FirstOrDefaultAsync(item => item.Id == supplyId, cancellationToken)
            ?? throw ApiException.NotFound("El medicamento no existe.");
        var type = input.MovementType ?? throw ApiException.BadRequest("Indica el movimiento: compra, sacar, se acabó o ajuste.");
        if (!SupplyMovement.Types.Contains(type))
        {
            throw ApiException.BadRequest("Movimiento no válido.");
        }

        var date = input.MovementDate ?? RanchClock.Today;
        if (date > RanchClock.Today)
        {
            throw ApiException.Unprocessable("La fecha no puede ser futura.");
        }

        var quantity = input.Quantity ?? throw ApiException.BadRequest("Indica cuántos envases.");
        if (quantity is < 1 or > MaxPackages)
        {
            throw ApiException.Unprocessable($"Los envases van de 1 a {MaxPackages}.");
        }

        if (input.UnitCost is { } cost && (type != SupplyMovement.Purchase || cost < 0 || cost > MaxAmount || !TextInput.HasTwoDecimalsAtMost(cost)))
        {
            throw ApiException.Unprocessable(type != SupplyMovement.Purchase
                ? "Solo la compra lleva costo."
                : "El costo por envase va de $0 a $1,000,000 con dos decimales como máximo.");
        }

        var notes = TextInput.Clean(input.Notes);
        if (notes?.Length > 255)
        {
            throw ApiException.BadRequest("Las notas admiten hasta 255 caracteres.");
        }

        var stock = await db.SupplyStock.AsNoTracking().FirstAsync(item => item.SupplyId == supplyId, cancellationToken);
        if (type is SupplyMovement.TakeOut or SupplyMovement.AdjustOut && quantity > stock.InStorage)
        {
            throw ApiException.Unprocessable($"De {supply.CommercialName} hay {stock.InStorage} guardados; no se pueden sacar {quantity}.");
        }

        if (type == SupplyMovement.Finished && quantity > stock.InUse)
        {
            throw ApiException.Unprocessable($"De {supply.CommercialName} hay {stock.InUse} en uso; no se pueden terminar {quantity}.");
        }

        var movement = new SupplyMovement
        {
            SupplyId = supplyId,
            MovementDate = date,
            MovementType = type,
            Quantity = quantity,
            UnitCost = input.UnitCost,
            Notes = notes,
        };
        db.SupplyMovements.Add(movement);
        await db.SaveChangesAsync(cancellationToken);
        return new SupplyMovementItem(movement.Id, supplyId, supply.CommercialName, date, type, quantity, movement.UnitCost, notes);
    }

    public async Task DeleteMovementAsync(int id, CancellationToken cancellationToken)
    {
        var movement = await db.SupplyMovements.FirstOrDefaultAsync(item => item.Id == id, cancellationToken)
            ?? throw ApiException.NotFound("El movimiento no existe.");
        movement.DeletedAt = DateTime.UtcNow;
        movement.Status = 0;
        await db.SaveChangesAsync(cancellationToken);
        var stock = await db.SupplyStock.AsNoTracking().FirstAsync(item => item.SupplyId == movement.SupplyId, cancellationToken);
        if (stock.InStorage < 0 || stock.InUse < 0)
        {
            movement.DeletedAt = null;
            movement.Status = 1;
            await db.SaveChangesAsync(cancellationToken);
            throw ApiException.Conflict("Sin ese movimiento el almacén quedaría en negativo; elimina primero los movimientos posteriores.");
        }
    }

    private async Task<List<MedicationItem>> WithStockAsync(IReadOnlyList<MedicationItem> medications, CancellationToken cancellationToken)
    {
        var ids = medications.Select(item => item.Id).ToList();
        var stock = await db.SupplyStock.AsNoTracking().Where(item => ids.Contains(item.SupplyId))
            .ToDictionaryAsync(item => item.SupplyId, cancellationToken);
        return medications
            .Select(item => stock.TryGetValue(item.Id, out var row) ? item with { InStorage = (int)row.InStorage, InUse = (int)row.InUse } : item)
            .ToList();
    }
}
