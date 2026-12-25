Scriptname ACE_PlayerAlias extends ReferenceAlias
{Avertit le contrôleur des chargements de partie.}

Event OnPlayerLoadGame()
	(GetOwningQuest() as ACE_MerchantController).Refresh()
EndEvent
