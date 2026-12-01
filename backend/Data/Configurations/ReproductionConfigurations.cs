using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using TecNM.Api.Core.Entities;

namespace TecNM.Api.Data.Configurations;

public sealed class BirthEventConfiguration : IEntityTypeConfiguration<BirthEvent>
{
    public void Configure(EntityTypeBuilder<BirthEvent> builder)
    {
        builder.ToTable("birth_events");
        builder.HasOne(birth => birth.Dam).WithMany().HasForeignKey(birth => birth.DamId);
        builder.HasOne(birth => birth.Sire).WithMany().HasForeignKey(birth => birth.SireId);
        builder.HasMany(birth => birth.Offspring).WithOne().HasForeignKey(animal => animal.BirthEventId);
        builder.HasQueryFilter(birth => birth.DeletedAt == null);
    }
}
