/**
 * Creates the Green Metrics Studio needs survey as a Google Form, with a linked response sheet.
 *
 * How to run it (about 2 minutes):
 *   1. Open https://script.google.com and select "New project".
 *   2. Delete the sample code, paste this whole file, and save.
 *   3. Select the function "createSurvey" and select "Run".
 *   4. Allow the permissions Google asks for (it creates a form and a sheet in YOUR Drive only).
 *   5. Open "Execution log": it shows the link to share and the link to edit the form.
 *
 * The form does not collect e-mail addresses. Only people who volunteer for the
 * 20-minute test leave a name or contact, and that question is optional.
 * Running the script again creates a second, separate form.
 */

const TITLE = 'Green chemistry in our lab projects (8 minutes)';

const DESCRIPTION = [
  'I am building Green Metrics Studio, a tool that scores how green a reaction is, explains why, ' +
  'and suggests greener alternatives. Before I develop it further, I want to know how you work today ' +
  'and what would actually help you.',
  '',
  '• It takes about 8 minutes. All questions are about your own project work.',
  '• It is anonymous: e-mail addresses are not collected. The last question asks for a name only if ' +
  'you want to try the tool.',
  '• Taking part is voluntary. You can skip any question that is not marked as required.',
  '• The answers are used only to plan this student project and are reported as counts, never by name.',
  '',
  'Questions or concerns: contact me directly.'
].join('\n');

const REACTION_TYPES = [
  'Amide coupling (e.g. HATU, EDC, T3P)',
  'Suzuki-Miyaura or other Pd cross-coupling',
  'Reductive amination',
  'Protection / deprotection (Boc, Cbz, esters...)',
  'Oxidation or reduction',
  'Esterification / acylation',
  'Alkylation / substitution'
];

function createSurvey() {
  const form = FormApp.create(TITLE);
  form.setDescription(DESCRIPTION)
      .setCollectEmail(false)
      .setAllowResponseEdits(false)
      .setProgressBar(true)
      .setConfirmationMessage('Thank you. Your answers help decide what the tool should do next.');

  // ---------------------------------------------------------------- Section 1: everyone
  form.addMultipleChoiceItem()
      .setTitle('1. What is the main area of your project?')
      .setChoiceValues(['Synthesis (making compounds)', 'Formulation', 'Analysis / analytical method development',
                        'Biology / pharmacology'])
      .showOtherOption(true)
      .setRequired(true);

  // The choices of question 2 are set at the end, after the sections they jump to exist.
  const runsReactions = form.addMultipleChoiceItem()
      .setTitle('2. Do you run chemical reactions in your project work?')
      .setHelpText('Any reaction that makes or changes a compound, including work-up and purification.')
      .setRequired(true);

  // ---------------------------------------------------------------- Section 2: people who run reactions
  const reactionSection = form.addPageBreakItem()
      .setTitle('Your reactions')
      .setHelpText('Please think about what you actually did in the last 6 months, not what you would ideally do.');

  form.addCheckboxItem()
      .setTitle('3. Which reaction types do you run most often?')
      .setHelpText('Choose all that apply.')
      .setChoiceValues(REACTION_TYPES)
      .showOtherOption(true)
      .setRequired(true);

  form.addMultipleChoiceItem()
      .setTitle('4. In the last 6 months, did you calculate any green metric for one of your reactions? (Yield does not count.)')
      .setChoiceValues(['No', 'Yes, by hand', 'Yes, in a spreadsheet', 'Yes, with a software or online tool'])
      .setRequired(true);

  form.addCheckboxItem()
      .setTitle('4b. If yes: which metrics?')
      .setChoiceValues(['Atom economy', 'E-factor', 'Process mass intensity (PMI)', 'Reaction mass efficiency (RME)',
                        'EcoScale', 'A solvent guide ranking (e.g. CHEM21, GSK)'])
      .showOtherOption(true)
      .setRequired(false);

  form.addMultipleChoiceItem()
      .setTitle('5. In the last 6 months, did you change a solvent, reagent or work-up step for a safety, waste or environmental reason?')
      .setChoiceValues(['Yes', 'No', 'I considered it but did not change it'])
      .setRequired(true);

  form.addParagraphTextItem()
      .setTitle('5b. If yes or considered: what did you change (or want to change), and why?')
      .setHelpText('For example: "replaced DCM by ethyl acetate in the extraction because of toxicity".')
      .setRequired(false);

  form.addCheckboxItem()
      .setTitle('5c. If yes or considered: where did the idea for the alternative come from?')
      .setChoiceValues(['My supervisor or a lab colleague', 'A paper with a similar reaction', 'A solvent selection guide',
                        'Safety data sheet', 'An online search or AI tool', 'My own knowledge'])
      .showOtherOption(true)
      .setRequired(false);

  form.addCheckboxItem()
      .setTitle('6. How do you usually find out the hazards of a chemical you use?')
      .setChoiceValues(['Safety data sheet (SDS)', 'The bottle label', 'PubChem or a similar database',
                        'My supervisor or lab colleagues', 'I usually do not check'])
      .showOtherOption(true)
      .setRequired(true);

  form.addMultipleChoiceItem()
      .setTitle('7. Do your lab notes record the amounts of extraction, washing and column solvents?')
      .setChoiceValues(['Always', 'Sometimes', 'Rarely or never', 'I do not do work-up or columns'])
      .setRequired(true);

  form.addCheckboxItem()
      .setTitle('8. Suppose a tool suggested a greener change for one of your reactions. What would you need before you tried it?')
      .setHelpText('Choose all that apply.')
      .setChoiceValues(['A published reference where the change worked', 'Examples of similar reactions that used it',
                        'Evidence that the yield stays acceptable', 'Evidence that it is not more hazardous',
                        'Evidence that it is not more expensive', 'My supervisor\'s approval',
                        'I would not try a suggestion from a tool'])
      .showOtherOption(true)
      .setRequired(true);

  form.addCheckboxItem()
      .setTitle('9. What stops you from making your reactions greener now? (choose up to 3)')
      .setChoiceValues(['No time', 'Not required by my supervisor or project', 'I do not know the greener alternatives',
                        'I do not trust that the alternative will work', 'The greener chemicals are not available in the lab',
                        'Cost', 'Nothing: I already do it', 'It is not important for my project'])
      .showOtherOption(true)
      .setValidation(FormApp.createCheckboxValidation()
          .setHelpText('Please choose at most 3.')
          .requireSelectAtMost(3)
          .build())
      .setRequired(true);

  // ---------------------------------------------------------------- Section 3: everyone
  const everyoneSection = form.addPageBreakItem()
      .setTitle('Green aspects of your project')
      .setHelpText('These questions are for everyone, also if you do not run reactions.');

  form.addCheckboxItem()
      .setTitle('10. Which of these green aspects matter in your project work?')
      .setHelpText('Choose all that apply.')
      .setChoiceValues(['Reagents and solvents in reactions', 'Solvents in analytical methods (HPLC mobile phase, sample preparation)',
                        'Solvents and excipients in formulation processes (granulation, coating, spray drying)',
                        'Energy use of equipment', 'Disposal of hazardous waste', 'None of these'])
      .showOtherOption(true)
      .setRequired(true);

  form.addMultipleChoiceItem()
      .setTitle('11. If you develop or run analytical methods: in the last 6 months, did you consider the greenness of a method (e.g. acetonitrile use, solvent volume per sample)?')
      .setChoiceValues(['Yes', 'No', 'I do not develop or run analytical methods'])
      .setRequired(false);

  form.addParagraphTextItem()
      .setTitle('12. What is the most wasteful or hazardous part of your lab work today?')
      .setHelpText('One or two sentences are enough.')
      .setRequired(false);

  // ---------------------------------------------------------------- Section 4: volunteers
  form.addPageBreakItem()
      .setTitle('Try the tool (optional)')
      .setHelpText('I am looking for 4-6 people to enter one of their own reactions in the tool while I watch, ' +
                   'to see where it helps and where it is confusing. It takes about 20 minutes.');

  form.addMultipleChoiceItem()
      .setTitle('13. Would you give 20 minutes to try the tool on one of your own reactions?')
      .setChoiceValues(['Yes', 'Maybe later', 'No'])
      .setRequired(false);

  form.addTextItem()
      .setTitle('13b. If yes: your name or how I can contact you')
      .setHelpText('Only if you answered yes. This is the only question that identifies you.')
      .setRequired(false);

  form.addParagraphTextItem()
      .setTitle('14. Anything else you want to tell me?')
      .setRequired(false);

  // ---------------------------------------------------------------- Branching for question 2
  runsReactions.setChoices([
    runsReactions.createChoice('Yes', reactionSection),
    runsReactions.createChoice('No', everyoneSection)
  ]);

  // ---------------------------------------------------------------- Response sheet
  const sheet = SpreadsheetApp.create(TITLE + ' (responses)');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, sheet.getId());

  Logger.log('Link to share with respondents: ' + form.getPublishedUrl());
  Logger.log('Link to edit the form:          ' + form.getEditUrl());
  Logger.log('Response sheet:                 ' + sheet.getUrl());
}
