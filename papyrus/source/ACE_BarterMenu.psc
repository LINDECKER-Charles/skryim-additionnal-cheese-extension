Scriptname ACE_BarterMenu Hidden
{Menu de troc ouvert : taille de sa liste, redessin et réouverture. Demande SKSE.}

String Function Name() Global
	Return "BarterMenu"
EndFunction

Int Function ListSize() Global
{Nombre de lignes de la liste, marchand et joueur confondus ; 0 si l'interface ne se laisse pas lire.}
	Int size = UI.GetInt(Name(), "_root.Menu_mc.inventoryLists.itemList.entryList.length")
	If size == 0
		; Interface d'origine, sans SkyUI.
		size = UI.GetInt(Name(), "_root.Menu_mc.InventoryLists_mc.ItemsList.entryList.length")
	EndIf
	Return size
EndFunction

Bool Function Redraw(Form akNothing, Int aiFormerSize) Global
{Redessine la liste ; vrai si sa taille a changé dans la seconde. akNothing : liste vide, dont l'ajout ne donne rien au joueur.}
	Game.GetPlayer().AddItem(akNothing, 1, True)
	Int tries = 10
	While aiFormerSize > 0 && tries > 0
		Utility.WaitMenuMode(0.1)
		If !UI.IsMenuOpen(Name())
			Return False
		EndIf
		If ListSize() != aiFormerSize
			Return True
		EndIf
		tries -= 1
	EndWhile
	Return False
EndFunction

Bool Function Close() Global
{Ferme le troc comme le fait son bouton Quitter ; vrai une fois fermé.}
	UI.InvokeString(Name(), "_global.skse.CloseMenu", Name())
	Int tries = 20
	While UI.IsMenuOpen(Name()) && tries > 0
		Utility.WaitMenuMode(0.05)
		tries -= 1
	EndWhile
	Return !UI.IsMenuOpen(Name())
EndFunction
