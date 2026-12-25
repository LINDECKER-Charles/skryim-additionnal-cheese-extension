Scriptname SKI_ConfigBase extends SKI_QuestBase Hidden
{Ébauche de compilation : seules les signatures utilisées. Jamais livrée, SkyUI fournit le vrai script.}

Int Property OPTION_FLAG_NONE = 0 AutoReadOnly
Int Property OPTION_FLAG_DISABLED = 1 AutoReadOnly
Int Property TOP_TO_BOTTOM = 2 AutoReadOnly

String Property ModName Auto
String[] Property Pages Auto

Event OnConfigInit()
EndEvent

Event OnConfigClose()
EndEvent

Event OnPageReset(String a_page)
EndEvent

Event OnOptionHighlight(Int a_option)
EndEvent

Event OnOptionSelect(Int a_option)
EndEvent

Event OnOptionDefault(Int a_option)
EndEvent

Event OnOptionSliderOpen(Int a_option)
EndEvent

Event OnOptionSliderAccept(Int a_option, Float a_value)
EndEvent

Event OnOptionMenuOpen(Int a_option)
EndEvent

Event OnOptionMenuAccept(Int a_option, Int a_index)
EndEvent

Function SetCursorPosition(Int a_position)
EndFunction

Function SetCursorFillMode(Int a_fillMode)
EndFunction

Int Function AddHeaderOption(String a_text, Int a_flags = 0)
EndFunction

Int Function AddTextOption(String a_text, String a_value, Int a_flags = 0)
EndFunction

Int Function AddToggleOption(String a_text, Bool a_checked, Int a_flags = 0)
EndFunction

Int Function AddSliderOption(String a_text, Float a_value, String a_formatString = "{0}", Int a_flags = 0)
EndFunction

Int Function AddMenuOption(String a_text, String a_value, Int a_flags = 0)
EndFunction

Function SetTextOptionValue(Int a_option, String a_value, Bool a_noUpdate = False)
EndFunction

Function SetToggleOptionValue(Int a_option, Bool a_checked, Bool a_noUpdate = False)
EndFunction

Function SetSliderOptionValue(Int a_option, Float a_value, String a_formatString = "{0}", Bool a_noUpdate = False)
EndFunction

Function SetMenuOptionValue(Int a_option, String a_value, Bool a_noUpdate = False)
EndFunction

Function SetSliderDialogStartValue(Float a_value)
EndFunction

Function SetSliderDialogDefaultValue(Float a_value)
EndFunction

Function SetSliderDialogRange(Float a_minValue, Float a_maxValue)
EndFunction

Function SetSliderDialogInterval(Float a_value)
EndFunction

Function SetMenuDialogStartIndex(Int a_value)
EndFunction

Function SetMenuDialogDefaultIndex(Int a_value)
EndFunction

Function SetMenuDialogOptions(String[] a_options)
EndFunction

Function SetInfoText(String a_text)
EndFunction
