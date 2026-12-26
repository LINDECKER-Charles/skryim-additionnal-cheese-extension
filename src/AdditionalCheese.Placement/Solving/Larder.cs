using System.Numerics;
using AdditionalCheese.Generator;
using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Modules.Placement;
using AdditionalCheese.Placement.Assets;
using AdditionalCheese.Placement.Geometry;
using AdditionalCheese.Placement.World;

namespace AdditionalCheese.Placement.Solving;

/// <summary>Pose de repos de chaque modèle de fromage, mesurée sur les maillages du mod.</summary>
internal sealed class Larder
{
    private const float MinStability = 12;

    private readonly Dictionary<(string Cheese, CheeseVariant Variant), RestPose> _poses = [];

    /// <param name="data">Dossier <c>Data</c> qui contient les maillages construits du mod.</param>
    public Larder(CheeseCatalog catalog, string data)
        : this(catalog, (cheese, variant) =>
        {
            var file = Path.Combine(data, "meshes", cheese.ModelPath(variant));
            return File.Exists(file) ? NifReader.Read(File.ReadAllBytes(file)) : throw new GeneratorException($"Maillage absent : {file}");
        })
    {
    }

    public Larder(CheeseCatalog catalog, Func<Cheese, CheeseVariant, TriangleMesh> mesh)
    {
        foreach (var cheese in catalog.Cheeses)
        {
            foreach (var variant in cheese.Variants)
            {
                var pose = RestPose.Of(mesh(cheese, variant));
                if (pose.Shape.TippingDegrees >= MinStability)
                {
                    _poses[(cheese.Id, variant)] = pose;
                }
            }
        }
    }

    public RestPose this[Cheese cheese, CheeseVariant variant] => _poses[(cheese.Id, variant)];

    /// <summary>Pose d'un placement déjà figé, relative à une origine en repère monde.</summary>
    public Pose PoseOf(CheesePlacement placement, Vector3 origin)
    {
        var rest = _poses[(placement.Cheese, placement.Variant)];
        var at = new Vector3(placement.Position[0], placement.Position[1], placement.Position[2]);
        var turn = Matrix4x4.Transpose(rest.Tilt) * Convention.ToWorld(new Vector3(placement.Rotation[0], placement.Rotation[1], placement.Rotation[2]), 1, Vector3.Zero);
        return new Pose(rest.Shape, at - origin + new Vector3(0, 0, rest.Shape.Bottom - Pose.Clearance), MathF.Atan2(turn.M12, turn.M11));
    }

    /// <summary>Faux pour un modèle absent, ou trop instable pour être posé à la main.</summary>
    public bool Has(Cheese cheese, CheeseVariant variant) => _poses.ContainsKey((cheese.Id, variant));
}
