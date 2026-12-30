Scriptname ACE_LootController extends Quest
{Ajoute des fromages aux vivres des tonneaux, des sacs et des corps, sans rien retirer.

Les listes du jeu ne donnent qu'une entrée à la fois : y ajouter un fromage seul prendrait la place d'un légume. Le script y ajoute
donc un lot, qui refait le tirage habituel et y joint un fromage. Une entrée ajoutée reste dans la sauvegarde : une seule fois par partie.
Sans SKSE, le script reste inactif.}

LeveledItem[] Property Targets Auto
{Listes de vivres du jeu. Les trois tableaux suivants vont dans le même ordre.}
LeveledItem[] Property Usual Auto
{Copie de chaque liste, vide au départ.}
LeveledItem[] Property Batches Auto
{Lot à ajouter : la copie, plus un fromage.}
Int[] Property Shares Auto
{Pour cent des tirages accompagnés d'un fromage.}
GlobalVariable Property Added Auto
{Hors du script, dont les variables repartent de zéro au démarrage de la quête.}

Int Property MAX_ENTRIES = 255 AutoReadOnly
{Limite du moteur pour une liste à niveaux.}

Event OnInit()
	Refresh()
EndEvent

Function Refresh()
	If Added.GetValueInt() > 0 || SKSE.GetVersion() <= 0
		Return
	EndIf
	Added.SetValueInt(1)
	Int i = 0
	While i < Targets.Length
		Blend(Targets[i], Usual[i], Batches[i], Shares[i])
		i += 1
	EndWhile
EndFunction

Function Blend(LeveledItem akTarget, LeveledItem akUsual, LeveledItem akBatch, Int aiShare)
	Int size = akTarget.GetNumForms()
	Int lots = BatchCount(size, aiShare)
	If size == 0 || size + lots > MAX_ENTRIES
		Return
	EndIf
	; La copie d'abord : une fois le lot ajouté, la liste se contiendrait elle-même.
	Int i = 0
	While i < size
		Form entry = akTarget.GetNthForm(i)
		If entry
			akUsual.AddForm(entry, akTarget.GetNthLevel(i), akTarget.GetNthCount(i))
		EndIf
		i += 1
	EndWhile
	While lots > 0
		akTarget.AddForm(akBatch, 1, 1)
		lots -= 1
	EndWhile
EndFunction

Int Function BatchCount(Int aiSize, Int aiShare) Global
{Lots à ajouter à une liste de aiSize entrées pour qu'ils fassent aiShare pour cent de ses tirages, à une entrée près et jamais zéro.}
	Int count = (aiSize * aiShare + (100 - aiShare) / 2) / (100 - aiShare)
	If count < 1
		Return 1
	EndIf
	Return count
EndFunction
