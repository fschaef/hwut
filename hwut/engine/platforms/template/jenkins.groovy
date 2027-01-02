// RUNS THE TESTS OF THIS PROJECT ON SEVERAL MACHINES OF A JENKINS AT ONCE.
// Written by hwut from HWUT_ROOT/setup.conf, section 'service': change that file,
// not this one. Where the two differ, hwut writes this one anew.
//
// 'hwut.run.indirect jenkins --runners=3', called at your desk, sends Jenkins the
// request to run this file, with NUMBER_OF_HOSTS = 3, and shows the end.
//
// THE JOB OF JENKINS, set up once by hand:
//   - 'New Item', 'Pipeline'.
//   - 'This project is parameterized': a String Parameter REVISION. Its default is
//     what Jenkins checks out when nobody asks for a commit: a branch.
//   - 'Pipeline script from SCM': your repository; 'Branch Specifier': ${REVISION};
//     'Script Path': Jenkinsfile.hwut; NO tick at 'Lightweight checkout', with it
//     Jenkins finds no bare commit.
//   - 'Build' it once by hand. Jenkins drops, without a word, every parameter that
//     it does not know, and it learns the others below from this first build, which
//     does no more and ends red.
// THE MACHINES need: git, and python3 (@[PYTHON_LEAST]@ or later) with its 'venv'.
//
// WHAT IT DOES, as a program:
//
//     LIST_OF_HOST_NAMES = make the plan(NUMBER_OF_HOSTS)
//     for HOST_NAME in LIST_OF_HOST_NAMES, all at once:
//         run the tests of HOST_NAME
//     wait for all of them
//     collect the reports
//
// WORDS:
//   node    one place on a machine of Jenkins where commands can run. Jenkins
//           calls it 'executor', too. If fewer are free than asked for, the others
//           wait for one.
//   host    one of the nodes that run tests. The option '--runners' says 'runner';
//           it is the same thing.
//   plan    which host runs which tests. Every test stands under one host.
//   report  what the tests of one host came to: passed or failed
//   STASH   Jenkins' place for files during one build. No node sees the files of
//           another node. One puts a file into the STASH ('stash'), another one
//           takes it out ('unstash').
//   ARCHIVE Jenkins' place for files that stay after the build ('archiveArtifacts').
//           Your desk reads the result there, the next build reads how long the
//           tests took.
//
// WHO SENDS WHAT TO WHOM, from top to bottom:
//
//    your desk      Jenkins      Make the plan    Run the tests  Collect    STASH, ARCHIVE
//        | 3 hosts     |                                                       |
//        |------------>|                                                       |
//        |             | start         |                                       |
//        |             |-------------->|                                       |
//        |             |               | hwut.plan: plan.json                  |
//        |             |               |-------------------------------------->|
//        |             | host names    |                                       |
//        |             |<--------------|                                       |
//        |             | start 3 branches, one per host name                   |
//        |             |------------------------------>|                       |
//        |             |                               | hwut.run.remote_agent |
//        |             |                               | one report per branch |
//        |             |                               |---------------------->|
//        |             | all branches have ended: start          |             |
//        |             |---------------------------------------->|             |
//        |             |                                         | hwut.run    |
//        |             |                                         | RESULT      |
//        |             |                                         |------------>|
//        |             | green or red                            | hwut.gate   |
//        |             |<----------------------------------------|             |
//        | green/red   |                                                       |
//        |<------------|                                                       |
//        | RESULT      |                                                       |
//        |<--------------------------------------------------------------------|
//
// WHEN A TEST FAILS:
//   - The branch of its host stays green: it has done its work, the failure stands
//     in its report.
//   - 'Collect the reports' becomes red, and so does the build. The log names the
//     failed tests.
// WHEN A HOST BREAKS DOWN:
//   - The other hosts go on. 'Collect the reports' still runs, calls the tests of
//     that host 'untested', and becomes red.
//
// HOW TO READ THE LINES BELOW:
//   - Names in CAPITALS are chosen by hwut, but for WORKSPACE: the directory that a
//     node gives to this job.
//   - Groovy, the language of this file, writes '->' after the arguments of a
//     function without a name.
//   - sh '''...'''  calls the shell. What stands between the quotes reaches it as it
//     is. The parameters are variables of the shell, and only text: nothing in them
//     can become a command.
//   - THE PROJECT'S FILES stand in WORKSPACE/project, ours beside it: hwut records
//     results only for an unchanged project, and a new file in it would be a change.

pipeline {
  agent none                                  // each part below asks for its own node
  options { skipDefaultCheckout() }           // and gets the files itself
  parameters {                                // what comes with the request:
    string(name: 'NUMBER_OF_HOSTS', defaultValue: '@[NUMBER_OF_HOSTS]@')   // here: 3
    string(name: 'REVISION',        defaultValue: '@[BRANCH]@')   // the commit
    text(name: 'SELECTION',         defaultValue: '')   // the tests, as 'hwut.run'
                                                        // takes them, one word on
                                                        // a line
    text(name: 'WISHLIST',          defaultValue: '')   // the text of a wishlist
                                                        // file; both empty: all
    text(name: 'DURATIONS',         defaultValue: '')   // how long the tests took,
                                                        // as your desk knows it;
                                                        // packed by hwut
    string(name: 'START_WORD',      defaultValue: '')   // differs at each request:
                                                        // Jenkins makes ONE build
                                                        // of two equal ones
  }
@[OTHER_STARTS]@
  stages {

    stage('Are the parameters known?') {
      steps { script {
        if (!env.NUMBER_OF_HOSTS) {
          error 'THE FIRST BUILD: Jenkins has learnt the parameters. Start it again.'
        }
      } }
    }

    // ==== Make the plan =======================================================
    //      stashes  PLAN       { "hosts": { "jenkins-1": {its tests}, ... } }
    //      returns  LIST_OF_HOST_NAMES      jenkins-1, jenkins-2, jenkins-3
    stage('Make the plan') {
      steps { script { ON_A_NODE {
        // The result of the last build of all tests says how long each test took.
        // This needs the plugin 'Copy Artifact'. No plugin, no such build: no harm,
        // the plan then counts the tests instead of weighing them. What was taken
        // is put back at once, for the next build looks into this one.
        try {
          copyArtifacts projectName: env.JOB_NAME, selector: lastCompleted(),
                        filter: 'durations.report', optional: true
        } catch (NoSuchMethodError ignored) {
          echo "no plugin 'Copy Artifact': the plan counts the tests"
        }
        archiveArtifacts artifacts: 'durations.report', allowEmptyArchive: true
        sh '''
          # "$@" is the list of arguments for hwut.plan. First how long the tests
          # took: what your desk knows, then the last build for the others.
          set -- --durations="$WORKSPACE/durations.report"
          if [ -n "$DURATIONS" ]; then
              printf '%s\\n' "$DURATIONS" > "$WORKSPACE/desk.durations"
              set -- --durations="$WORKSPACE/desk.durations" "$@"
          fi
          # Each line of $SELECTION becomes one argument more.
          while IFS= read -r WORD; do
              if [ -n "$WORD" ]; then set -- "$@" "$WORD"; fi
          done <<END
$SELECTION
END
          if [ -n "$WISHLIST" ]; then
              printf '%s\\n' "$WISHLIST" > "$WORKSPACE/wishlist.txt"
              set -- "$@" --wishlist "$WORKSPACE/wishlist.txt"
          fi
          # hwut makes up the host names and writes plan.json. It runs no test.
          # It ends with 4 where no host can run some of the tests, and names them;
          # the others are run all the same.
          cd "$PROJECT"
          hwut.plan --runners="jenkins:$NUMBER_OF_HOSTS" \\
                    --json="$WORKSPACE/plan.json" "$@" || [ $? = 4 ]
        '''
        LIST_OF_HOST_NAMES = sh(returnStdout: true, script: '''
          python3 -c "import json; print('\\n'.join(json.load(open('plan.json'))['hosts']))"
        ''').trim().split('\\n')
        stash name: 'PLAN', includes: 'plan.json'
      } } }
    }

    // ==== Run the tests: one branch per host name =============================
    //      stashes  REPORT-<HOST_NAME>      what its tests came to
    stage('Run the tests') {
      steps { script {
        // THE LOOP. 'parallel' starts all branches of this list at the same time
        // and waits for them.
        def BRANCHES = [:]
        for (NAME in LIST_OF_HOST_NAMES) {
          def HOST_NAME = NAME                // a variable of this branch alone
          BRANCHES[HOST_NAME] = {
            // A host that breaks makes its branch red and not the build: the others
            // go on, and the reports are collected.
            catchError(buildResult: 'SUCCESS', stageResult: 'FAILURE') {
              ON_A_NODE {
@[PREPARE]@
                unstash 'PLAN'
                // In the second branch, HOST_NAME is 'jenkins-2': hwut runs the tests
                // that plan.json lists under "jenkins-2", and no others. This ends
                // green also when tests failed: they stand in the report. It ends
                // with 4 where a tool was missing: its tests stand there as not run.
                withEnv(["HOST_NAME=${HOST_NAME}"]) {
                  sh '''
                    cd "$PROJECT"
                    hwut.run.remote_agent "$HOST_NAME" --plan="$WORKSPACE/plan.json" \\
                                          --reports="$WORKSPACE/reports" || [ $? = 4 ]
                  '''
                }
                stash name: "REPORT-${HOST_NAME}", includes: 'reports/*.report'
              }
            }
            echo "HWUT HOST DONE: ${HOST_NAME}"     // your desk counts these lines
          }
        }
        parallel BRANCHES
      } }
    }

    // ==== Collect the reports =================================================
    //      archives  result.report          all reports as one, for your desk
    //      ends      green, if every test has passed; else red
    stage('Collect the reports') {
      steps { script { ON_A_NODE {
        unstash 'PLAN'
        for (NAME in LIST_OF_HOST_NAMES) {
          try { unstash "REPORT-${NAME}" }
          catch (hudson.AbortException ignored) { echo "${NAME} left no report" }
        }
        // With '--reports' hwut runs NO test: it reads the reports, shows them like
        // results of its own, and records them in the project's directories.
        // Failed tests do not end the build here: how hwut ended is kept in the file
        // 'exit', and the last step judges.
        sh '''
          mkdir -p reports
          cd "$PROJECT"
          EXIT=0
          hwut.run --plan="$WORKSPACE/plan.json" --reports="$WORKSPACE/reports" \\
                   --whole-report="$WORKSPACE/result.report" || EXIT=$?
          echo "$EXIT" > "$WORKSPACE/exit"
        '''
        archiveArtifacts artifacts: 'result.report'
        // Only where ALL tests were asked for: a build of a few would leave the next
        // plan without the time of the others.
        if (!params.SELECTION && !params.WISHLIST) {
          sh 'cp result.report durations.report'
          archiveArtifacts artifacts: 'durations.report'
        }
        // ALL tests were asked for: 'hwut.gate' reads what 'hwut.run' has recorded in
        // the project's directories. Red, if one test has failed or was not run.
        // SOME were asked for: red, if 'hwut.run' did not end with 0.
        sh '''
          cd "$PROJECT"
          if [ -z "$SELECTION$WISHLIST" ]; then hwut.gate
          else exit "$(cat "$WORKSPACE/exit")"; fi
        '''
      } } }
    }
  }
}

// WHAT EVERY PART NEEDS: a node, the project's files in 'project', and hwut. 'BODY'
// is what stands between the braces after ON_A_NODE. PROJECT, a variable of the
// shell, is the directory that holds HWUT_ROOT.
def ON_A_NODE(Closure BODY) {
  node(@[LABEL]@) {
    deleteDir()                               // nothing of the build before
    dir('project') { checkout scm }
    withEnv(["PROJECT=${env.WORKSPACE}/project/@[DIRECTORY]@",
             "PATH=@[FACES]@${env.WORKSPACE}/python/bin:${env.PATH}"]) {
      // A Python of our own, so that nothing is installed on the machine itself.
      sh 'python3 -m venv python'
@[INSTALL]@
      BODY()
    }
  }
}
