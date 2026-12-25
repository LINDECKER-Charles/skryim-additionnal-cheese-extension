Scriptname ACE_MerchantController extends Quest
{Garnit de fromages le coffre des marchands connus.

Le moteur vide le coffre d'un marchand à l'ouverture du troc, au plus tôt tous les iDaysToRespawnVendor jours et au premier troc de
chaque session de jeu. Un jeton invisible posé avec les fromages disparaît donc avec eux : son absence demande un réassort, sa
présence l'interdit. Son nombre d'exemplaires dit sous quels réglages le coffre a été garni.}

FormList Property StockLocal Auto
{Index des listes de tirage : terroir × 4 + palier. De même pour StockNear et, sans terroir, StockFar.}
FormList Property StockNear Auto
FormList Property StockFar Auto
FormList Property StockHerbs Auto
{Index des listes aux herbes : terroir, puis monde.}
FormList Property Terroirs Auto
{Fromages entiers de chaque terroir ; les pays chauds en dernier.}
FormList Property MerchantsByHold Auto
{Marchands de chaque châtellerie ; les itinérants en dernier.}
FormList Property MerchantsByType Auto
FormList Property PortMerchants Auto
FormList Property CapitalMerchants Auto
FormList Property ForeignMerchants Auto
{Jetons des marchands d'autres mods : nom = plugin, valeur = FormID local de la faction.}
FormList Property HoldLocations Auto
FormList Property AllCheeses Auto
FormList Property Nothing Auto
{Liste vide : l'ajouter au joueur redessine le troc ouvert sans rien lui donner.}
MiscObject Property Stamp Auto
GlobalVariable Property Quantity Auto
GlobalVariable Property Imported Auto
GlobalVariable Property Fine Auto
GlobalVariable Property ClosedTypes Auto
{Types de commerce fermés, un bit par type.}
GlobalVariable Property Revision Auto

Int Property TIERS = 4 AutoReadOnly
Int Property EVERY = 9999 AutoReadOnly
Float Property SHELF_DAYS = 7.0 AutoReadOnly
Int Property VERSION = 1 AutoReadOnly
{À augmenter quand les coffres déjà garnis doivent être repris après une mise à jour.}

Int _version
Bool _hasSkse
Faction[] _foreign
Bool _reopening

Event OnInit()
	Refresh()
EndEvent

Function Refresh()
{À chaque chargement : l'ordre de chargement a pu changer.}
	_hasSkse = SKSE.GetVersion() > 0
	_reopening = False
	If _hasSkse
		RegisterForMenu(ACE_BarterMenu.Name())
		ResolveForeignMerchants()
	EndIf
	If _version != VERSION
		_version = VERSION
		Invalidate()
	EndIf
EndFunction

Function Invalidate()
{Réglages changés ou réassort demandé : chaque coffre sera repris à sa prochaine ouverture.}
	Revision.SetValueInt(Revision.GetValueInt() + 1)
EndFunction

Event OnMenuOpen(String asMenuName)
	Bool reopened = _reopening
	_reopening = False
	Actor trader = Game.GetDialogueTarget() as Actor
	If asMenuName != ACE_BarterMenu.Name() || !trader
		Return
	EndIf
	Int size = ACE_BarterMenu.ListSize()
	Faction[] factions = trader.GetFactions(-128, 127)
	Int i = 0
	While i < factions.Length
		Form merchant = KnownMerchant(factions[i])
		ObjectReference chest = None
		If merchant
			chest = factions[i].GetMerchantContainer()
		EndIf
		If chest
			If Restock(chest, merchant, CurrentHold())
				String outcome = ShowStock(trader, size, !reopened)
				Debug.Trace("[ACE] " + trader + " : " + chest.GetItemCount(AllCheeses) + " fromages, " + outcome)
			EndIf
			Return
		EndIf
		i += 1
	EndWhile
EndEvent

String Function ShowStock(Actor akTrader, Int aiFormerSize, Bool abMayReopen)
{Fait apparaître dans le troc ouvert les fromages tout juste posés ; rend la voie suivie, pour la trace.}
	If ACE_BarterMenu.Redraw(Nothing, aiFormerSize)
		Return "redessin direct"
	EndIf
	If !UI.IsMenuOpen(ACE_BarterMenu.Name())
		Return "troc quitte avant le redessin"
	EndIf
	; Une seule réouverture, même si un mod fait vider le coffre à chaque troc (iDaysToRespawnVendor à 0).
	If !abMayReopen || !ACE_BarterMenu.Close()
		Return "redessin non confirme"
	EndIf
	_reopening = True
	akTrader.ShowBarterMenu()
	Return "reouverture"
EndFunction

Function OnPlayerTravel()
{Repli sans SKSE : garnit les coffres de la châtellerie et des itinérants à l'arrivée.}
	If _hasSkse
		Return
	EndIf
	Int hold = CurrentHold()
	If hold < 0
		Return
	EndIf
	RestockAll(MerchantsByHold.GetAt(hold) as FormList, hold)
	RestockAll(MerchantsByHold.GetAt(HoldLocations.GetSize()) as FormList, hold)
EndFunction

Int Function CurrentHold()
{Rang de la châtellerie du joueur, ou -1.}
	Actor player = Game.GetPlayer()
	Int i = HoldLocations.GetSize() - 1
	While i >= 0 && !player.IsInLocation(HoldLocations.GetAt(i) as Location)
		i -= 1
	EndWhile
	Return i
EndFunction

Bool Function IsOpen(Int aiType)
	Return (ClosedTypes.GetValueInt() / Bit(aiType)) % 2 == 0
EndFunction

Function SetOpen(Int aiType, Bool abOpen)
	If abOpen && !IsOpen(aiType)
		ClosedTypes.SetValueInt(ClosedTypes.GetValueInt() - Bit(aiType))
	ElseIf !abOpen && IsOpen(aiType)
		ClosedTypes.SetValueInt(ClosedTypes.GetValueInt() + Bit(aiType))
	EndIf
EndFunction

Int Function CountForeign()
	Int found = 0
	Int i = 0
	While i < _foreign.Length
		If _foreign[i]
			found += 1
		EndIf
		i += 1
	EndWhile
	Return found
EndFunction

Function ResolveForeignMerchants()
	_foreign = new Faction[64]
	Int i = 0
	While i < ForeignMerchants.GetSize() && i < _foreign.Length
		Form token = ForeignMerchants.GetAt(i)
		If Game.IsPluginInstalled(token.GetName())
			_foreign[i] = Game.GetFormFromFile(token.GetGoldValue(), token.GetName()) as Faction
		EndIf
		i += 1
	EndWhile
EndFunction

Form Function KnownMerchant(Faction akFaction)
{Forme sous laquelle les listes classent cette faction, ou None.}
	If IndexOfGroup(MerchantsByType, akFaction) >= 0
		Return akFaction
	EndIf
	Int i = _foreign.Find(akFaction)
	If i >= 0
		Return ForeignMerchants.GetAt(i)
	EndIf
	Return None
EndFunction

Int Function IndexOfGroup(FormList akGroups, Form akMember)
	Int i = akGroups.GetSize() - 1
	While i >= 0 && !(akGroups.GetAt(i) as FormList).HasForm(akMember)
		i -= 1
	EndWhile
	Return i
EndFunction

Function RestockAll(FormList akMerchants, Int aiHold)
	Int i = 0
	While i < akMerchants.GetSize()
		ObjectReference chest = akMerchants.GetAt(i) as ObjectReference
		If chest
			Restock(chest, chest, aiHold)
		EndIf
		i += 1
	EndWhile
EndFunction

Bool Function Restock(ObjectReference akChest, Form akMerchant, Int aiPlayerHold)
{Remet le coffre à jour si besoin ; vrai si son contenu a changé.}
	Int current = Revision.GetValueInt() + (Utility.GetCurrentGameTime() / SHELF_DAYS) as Int
	Int held = akChest.GetItemCount(Stamp)
	Int type = IndexOfGroup(MerchantsByType, akMerchant)
	Bool open = Quantity.GetValueInt() > 0 && IsOpen(type)
	If (open && held == current) || (!open && held == 0)
		Return False
	EndIf
	If open
		; Le jeton d'abord : un second appel pendant le garnissage s'arrête là.
		akChest.AddItem(Stamp, current, True)
	EndIf
	If held > 0
		akChest.RemoveItem(Stamp, held, True)
		akChest.RemoveItem(AllCheeses, EVERY, True)
	EndIf
	If open
		Fill(akChest, akMerchant, type, aiPlayerHold)
	EndIf
	Return True
EndFunction

Function Fill(ObjectReference akChest, Form akMerchant, Int aiType, Int aiPlayerHold)
	Int level = Quantity.GetValueInt()
	Int home = IndexOfGroup(MerchantsByHold, akMerchant)
	If home == HoldLocations.GetSize()
		home = aiPlayerHold
	EndIf
	Int outside = ImportShare(akMerchant, aiType)
	Int farShare = outside * outside / 100
	Int draws = ACE_Assortment.Draws(aiType, level)

	Int herbs = Portion(draws, ACE_Assortment.HerbShare(aiType))
	Int farHerbs = Portion(herbs, farShare)
	If home < 0
		farHerbs = herbs
	EndIf
	Draw(akChest, StockHerbs, home, herbs - farHerbs)
	Draw(akChest, StockHerbs, StockHerbs.GetSize() - 1, farHerbs)

	Int others = draws - herbs
	Int distant = Portion(others, farShare)
	Int around = Portion(others - distant, NearShare(outside, farShare))
	Int own = others - distant - around
	Int origin = home
	FormList region = StockNear
	If ACE_Assortment.IsCaravan(aiType)
		; Les caravanes vendent leurs pays chauds, complétés par le terroir où elles campent.
		origin = Terroirs.GetSize() - 1
		region = StockLocal
	EndIf
	If home < 0
		distant += around
		around = 0
	EndIf
	If origin < 0
		distant += own
		own = 0
	EndIf
	DrawTiers(akChest, StockLocal, origin, own, aiType)
	DrawTiers(akChest, region, home, around, aiType)
	DrawTiers(akChest, StockFar, 0, distant, aiType)

	If level == ACE_Assortment.MaxLevel() && ACE_Assortment.HasFullTerroir(aiType) && origin >= 0
		akChest.AddItem(Terroirs.GetAt(origin), 1, True)
	EndIf
EndFunction

Int Function ImportShare(Form akMerchant, Int aiType)
{Part des tirages venue d'ailleurs, en pourcentage. Le réglage à zéro reste un marché strictement local.}
	Int share = Imported.GetValueInt()
	If share <= 0
		Return 0
	EndIf
	share += ACE_Assortment.ImportBonus(aiType)
	If PortMerchants.HasForm(akMerchant)
		share += ACE_Assortment.PortBonus()
	ElseIf CapitalMerchants.HasForm(akMerchant)
		share += ACE_Assortment.CapitalBonus()
	EndIf
	Return AtMost(share, 100)
EndFunction

Int Function NearShare(Int aiOutside, Int aiFar)
{Part de la région dans ce qui reste une fois les produits lointains servis.}
	If aiFar >= 100
		Return 0
	EndIf
	Return (aiOutside - aiFar) * 100 / (100 - aiFar)
EndFunction

Function DrawTiers(ObjectReference akChest, FormList akIndex, Int aiTerroir, Int aiCount, Int aiType)
	If aiCount <= 0
		Return
	EndIf
	Int fineShare = Fine.GetValueInt()
	If fineShare > 0
		fineShare = AtMost(fineShare + ACE_Assortment.FineBonus(aiType), 100)
	EndIf
	Int whole = Portion(aiCount, ACE_Assortment.WholeShare(aiType))
	Int fineWhole = Portion(whole, fineShare)
	Int finePortion = Portion(aiCount - whole, fineShare)
	Int row = aiTerroir * TIERS
	Draw(akChest, akIndex, row, whole - fineWhole)
	Draw(akChest, akIndex, row + 1, fineWhole)
	Draw(akChest, akIndex, row + 2, aiCount - whole - finePortion)
	Draw(akChest, akIndex, row + 3, finePortion)
EndFunction

Function Draw(ObjectReference akChest, FormList akIndex, Int aiRow, Int aiCount)
	If aiCount > 0
		akChest.AddItem(akIndex.GetAt(aiRow), aiCount, True)
	EndIf
EndFunction

Int Function Portion(Int aiCount, Int aiPercent)
{Part entière de aiCount, le reste étant joué au sort : la moyenne est exacte.}
	Int scaled = aiCount * aiPercent
	Int whole = scaled / 100
	If Utility.RandomInt(0, 99) < scaled % 100
		whole += 1
	EndIf
	Return whole
EndFunction

Int Function AtMost(Int aiValue, Int aiMax)
	If aiValue > aiMax
		Return aiMax
	EndIf
	Return aiValue
EndFunction

Int Function Bit(Int aiRank)
	Int value = 1
	While aiRank > 0
		value *= 2
		aiRank -= 1
	EndWhile
	Return value
EndFunction
