Scriptname ACE_LootAlias extends ReferenceAlias
{Avertit le contrôleur du butin des chargements de partie.}

Event OnPlayerLoadGame()
	(GetOwningQuest() as ACE_LootController).Refresh()
EndEvent
