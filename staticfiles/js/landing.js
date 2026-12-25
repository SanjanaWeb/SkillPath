(function () {
  var tabs = Array.prototype.slice.call(document.querySelectorAll('[data-story-tab]'));
  var panel = document.getElementById('story-panel');
  var title = document.getElementById('story-title');
  var copy = document.getElementById('story-copy');
  if (!tabs.length || !panel || !title || !copy) return;

  var stories = [
    {
      title: 'Prove what you know. Unlock roles. Get hired.',
      copy: 'Follow a structured Python roadmap, pass timed topic assessments, and apply to verified roles matched to your actual skills.'
    },
    {
      title: 'Learn. Follow your roadmap. Topic by topic.',
      copy: 'No random playlists. Master curated resources for each Python and backend skill in sequence with clear prerequisites.'
    },
    {
      title: 'Prove. Pass assessment. Get verified.',
      copy: 'Score 70% or higher on timed topic assessments to turn studied concepts into employer-trusted Verified Skills.'
    },
    {
      title: 'Hired. Skills unlock jobs.',
      copy: 'Every verified skill dynamically moves openings into Ready to Apply so you can focus where you qualify.'
    },
    {
      title: 'Hire Verified Talent. Zero fake resumes.',
      copy: 'Admin-verified employers post no-fee jobs and review candidates ranked strictly by verified skill match.'
    }
  ];

  function selectStory(index, focusTab) {
    var story = stories[index];
    if (!story) return;
    tabs.forEach(function (tab, tabIndex) {
      var selected = tabIndex === index;
      tab.classList.toggle('is-active', selected);
      tab.setAttribute('aria-selected', selected ? 'true' : 'false');
      tab.setAttribute('tabindex', selected ? '0' : '-1');
    });
    panel.setAttribute('aria-labelledby', tabs[index].id);
    title.textContent = story.title;
    copy.textContent = story.copy;
    if (focusTab) tabs[index].focus();
  }

  tabs.forEach(function (tab, index) {
    tab.addEventListener('click', function () { selectStory(index, false); });
    tab.addEventListener('keydown', function (event) {
      var nextIndex = index;
      if (event.key === 'ArrowRight') nextIndex = (index + 1) % tabs.length;
      else if (event.key === 'ArrowLeft') nextIndex = (index - 1 + tabs.length) % tabs.length;
      else if (event.key === 'Home') nextIndex = 0;
      else if (event.key === 'End') nextIndex = tabs.length - 1;
      else return;
      event.preventDefault();
      selectStory(nextIndex, true);
    });
  });
})();
