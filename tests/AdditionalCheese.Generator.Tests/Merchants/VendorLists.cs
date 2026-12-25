using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Plugins.Cache;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Tests.Merchants;

internal static class VendorLists
{
    /// <summary>VendorItemFood : sans ce mot-clé dans la liste du marchand, un fromage de son coffre n'apparaît pas au troc.</summary>
    private static readonly FormKey Food = FormKey.Factory("08CDEA:Skyrim.esm");

    public static bool IsFoodVendor(IFactionGetter faction, ILinkCache cache)
    {
        if (!faction.Flags.HasFlag(Faction.FactionFlag.Vendor) || faction.MerchantContainer.IsNull)
        {
            return false;
        }

        var listed = faction.VendorBuySellList.TryResolve(cache)?.Items.Any(i => i.FormKey == Food) ?? false;
        return listed != (faction.VendorValues?.NotSellBuy ?? false);
    }
}
