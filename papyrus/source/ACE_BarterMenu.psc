Scriptname ACE_BarterMenu Hidden
{Menu de troc ouvert : taille de sa liste, redessin et fermeture. Demande SKSE.}

String Function Name() Global
	Return "BarterMenu"
EndFunction

Bool Function IsOpenWith(Actor akTrader) Global
	Return UI.IsMenuOpen(Name()) && Game.GetDialogueTarget() == akTrader
EndFunction

Int Function ListSize() Global
{Nombre de lignes de la liste, marchand et joueur confondus ; -1 si l'interface ne se laisse pas lire.}
	String list = "_root.Menu_mc.inventoryLists.itemList"
	; Interface d'origine, sans SkyUI.
	String plainList = "_root.Menu_mc.InventoryLists_mc.ItemsList"
	Int size = UI.GetInt(Name(), list + ".entryList.length") + UI.GetInt(Name(), plainList + ".entryList.length")
	If size == 0 && !HasClip(list) && !HasClip(plainList)
		Return -1
	EndIf
	Return size
EndFunction

Bool Function HasClip(String asPath) Global
{UI.GetInt rend 0 pour une liste vide comme pour un chemin inconnu : le nom du clip les départage.}
	Return UI.GetString(Name(), asPath + "._name") != ""
EndFunction

Int Function SettledSize() Global
{Attend, une seconde au plus, que la liste soit remplie et cesse de changer. Rend 0 si elle reste vide, -1 si elle est illisible ou
ne se stabilise pas.}
	Int size = ListSize()
	Int steady = 0
	Int tries = 10
	While tries > 0 && UI.IsMenuOpen(Name())
		Utility.WaitMenuMode(0.1)
		Int now = ListSize()
		If now == size
			steady += 1
		Else
			steady = 0
			size = now
		EndIf
		If size > 0 && steady >= 2
			Return size
		EndIf
		tries -= 1
	EndWhile
	If steady < 2
		Return -1
	EndIf
	Return size
EndFunction

Bool Function Redraw(Form akNothing, Int aiFormerSize, Bool abLonger) Global
{Redessine la liste ; vrai si elle s'est allongée, ou raccourcie, dans la seconde. akNothing : liste vide, dont l'ajout ne donne rien au joueur.}
	Game.GetPlayer().AddItem(akNothing, 1, True)
	Int tries = 10
	While aiFormerSize >= 0 && tries > 0 && UI.IsMenuOpen(Name())
		Utility.WaitMenuMode(0.1)
		Int size = ListSize()
		If size >= 0 && size != aiFormerSize && (size > aiFormerSize) == abLonger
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
