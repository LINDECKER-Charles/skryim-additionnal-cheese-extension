Scriptname ACE_NightVision extends ActiveMagicEffect
{Vision nocturne d'un fromage. Une seule image pour tous les effets en cours : le plus récent la tient, et le suivant la reprend sans coupure quand il finit.
L'image s'efface tant qu'un pouvoir de vision du jeu est actif, puis revient ; ce script ne touche jamais à l'état de ces pouvoirs.}

ImageSpaceModifier Property View Auto
GlobalVariable Property Owner Auto
GlobalVariable Property Shown Auto
GlobalVariable Property GameState Auto

Int id = 0

Event OnEffectStart(Actor akTarget, Actor akCaster)
	If akTarget == Game.GetPlayer()
		id = Utility.RandomInt(1, 30000)
		TakeOver()
	EndIf
EndEvent

Event OnUpdate()
	Int holder = Owner.GetValueInt()
	If holder == 0
		TakeOver()
		Return
	EndIf
	If holder == id
		Refresh()
	EndIf
	RegisterForSingleUpdate(1.0)
EndEvent

Event OnPlayerLoadGame()
{Repose l'image : rien ne garantit qu'une sauvegarde la conserve.}
	If id != 0 && Owner.GetValueInt() == id && Shown.GetValueInt() == 1
		Hide()
		Refresh()
	EndIf
EndEvent

Event OnEffectFinish(Actor akTarget, Actor akCaster)
	If id == 0 || Owner.GetValueInt() != id
		Return
	EndIf
	; Copies locales : l'effet a disparu quand l'attente se termine.
	GlobalVariable holder = Owner
	GlobalVariable flag = Shown
	ImageSpaceModifier image = View
	holder.SetValueInt(0)
	; Plus long que le tour de garde d'un autre effet : s'il en reste un, il a repris l'image.
	Utility.Wait(1.5)
	If holder.GetValueInt() == 0 && flag.GetValueInt() == 1
		image.Remove()
		flag.SetValueInt(0)
	EndIf
EndEvent

Function TakeOver()
{Deux fromages mangés dans le même menu démarrent ensemble : le délai laisse le dernier inscrit agir seul.}
	Owner.SetValueInt(id)
	RegisterForSingleUpdate(0.1)
EndFunction

Function Refresh()
	Bool free = GameState.GetValueInt() == 0
	Bool visible = Shown.GetValueInt() == 1
	If free && !visible
		Shown.SetValueInt(1)
		View.Apply()
	ElseIf !free && visible
		Hide()
	EndIf
EndFunction

Function Hide()
	View.Remove()
	Shown.SetValueInt(0)
EndFunction
