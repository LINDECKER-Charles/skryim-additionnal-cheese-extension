Scriptname ACE_Assortment Hidden
{Assortiment de chaque type de commerce, écrit par tools/papyrus/compile.py depuis catalog/marchands.json.}

Int Function TypeCount() Global
	Return 5
EndFunction

Int Function MaxLevel() Global
	Return 4
EndFunction

Int Function DefaultQuantity() Global
	Return 2
EndFunction

Int Function DefaultImport() Global
	Return 25
EndFunction

Int Function DefaultFine() Global
	Return 20
EndFunction

Int Function PortBonus() Global
	Return 20
EndFunction

Int Function CapitalBonus() Global
	Return 10
EndFunction

String Function TypeId(Int aiType) Global
	String[] values = new String[5]
	values[0] = "auberge"
	values[1] = "etal"
	values[2] = "general"
	values[3] = "apothicaire"
	values[4] = "caravane"
	Return values[aiType]
EndFunction

Int Function Draws(Int aiType, Int aiLevel) Global
	Int[] values = new Int[25]
	values[0] = 0
	values[1] = 3
	values[2] = 6
	values[3] = 14
	values[4] = 32
	values[5] = 0
	values[6] = 4
	values[7] = 9
	values[8] = 20
	values[9] = 45
	values[10] = 0
	values[11] = 2
	values[12] = 4
	values[13] = 10
	values[14] = 28
	values[15] = 0
	values[16] = 1
	values[17] = 3
	values[18] = 7
	values[19] = 16
	values[20] = 0
	values[21] = 3
	values[22] = 7
	values[23] = 16
	values[24] = 36
	Return values[aiType * (MaxLevel() + 1) + aiLevel]
EndFunction

Int Function WholeShare(Int aiType) Global
	Int[] values = new Int[5]
	values[0] = 15
	values[1] = 70
	values[2] = 50
	values[3] = 25
	values[4] = 55
	Return values[aiType]
EndFunction

Int Function FineBonus(Int aiType) Global
	Int[] values = new Int[5]
	values[0] = 0
	values[1] = 0
	values[2] = 20
	values[3] = 0
	values[4] = 10
	Return values[aiType]
EndFunction

Int Function ImportBonus(Int aiType) Global
	Int[] values = new Int[5]
	values[0] = 0
	values[1] = 0
	values[2] = 15
	values[3] = 0
	values[4] = 5
	Return values[aiType]
EndFunction

Int Function HerbShare(Int aiType) Global
	Int[] values = new Int[5]
	values[0] = 0
	values[1] = 0
	values[2] = 0
	values[3] = 75
	values[4] = 0
	Return values[aiType]
EndFunction

Bool Function HasFullTerroir(Int aiType) Global
	Bool[] values = new Bool[5]
	values[0] = true
	values[1] = true
	values[2] = true
	values[3] = false
	values[4] = true
	Return values[aiType]
EndFunction

Bool Function IsCaravan(Int aiType) Global
	Bool[] values = new Bool[5]
	values[0] = false
	values[1] = false
	values[2] = false
	values[3] = false
	values[4] = true
	Return values[aiType]
EndFunction
